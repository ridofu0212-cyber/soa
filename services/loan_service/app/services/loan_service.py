from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Installment, Loan, LoanApplication, LoanProduct, utc_now
from ..schemas import ALLOWED_TERMS, ApplicationRequest, ApplicationResponse, ApplicationSummary
from ..schemas import InstallmentResponse, LoanResponse, Page, PreviewRequest, PreviewResponse
from ..schemas import ProductCreate, ProductPatch, ProductResponse, ScheduleRow
from .schedule import business_date, calculate_installment_schedule


def product_by_id(db: Session, product_id: UUID, *, active_only: bool = False) -> LoanProduct:
    product = db.get(LoanProduct, product_id)
    if product is None or (active_only and not product.is_active):
        raise ApiError(404, "PRODUCT_NOT_FOUND", "Không tìm thấy gói vay.")
    return product


def list_products(db: Session, limit: int, offset: int, *, active_only: bool) -> Page[ProductResponse]:
    query = select(LoanProduct)
    if active_only:
        query = query.where(LoanProduct.is_active.is_(True))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(LoanProduct.created_at, LoanProduct.id).offset(offset).limit(limit)).all()
    items = [ProductResponse.model_validate(row) for row in rows]
    return Page(items=items, total=total, limit=limit, offset=offset)


def save_product(db: Session, payload: ProductCreate | ProductPatch, product_id: UUID | None = None) -> ProductResponse:
    """Kiểm cả cặp min/max sau khi ghép PATCH với bản ghi hiện tại."""
    if product_id is None:
        product = LoanProduct(**payload.model_dump())
        db.add(product)
    else:
        product = db.scalar(select(LoanProduct).where(LoanProduct.id == product_id).with_for_update())
        if product is None:
            raise ApiError(404, "PRODUCT_NOT_FOUND", "Không tìm thấy gói vay.")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(product, field, value)

    if product.min_amount > product.max_amount:
        raise ApiError(422, "INVALID_PRODUCT_LIMITS", "Hạn mức tối đa phải lớn hơn hoặc bằng tối thiểu.")
    db.flush()
    response = ProductResponse.model_validate(product)
    db.commit()
    return response


def product_rejection(product: LoanProduct, payload: PreviewRequest) -> tuple[str, str] | None:
    if not product.is_active:
        return "PRODUCT_INACTIVE", "Gói vay hiện không hoạt động."
    if not product.min_amount <= payload.requested_amount <= product.max_amount:
        return "AMOUNT_OUT_OF_RANGE", "Số tiền nằm ngoài hạn mức của gói vay."
    # Dữ liệu gói cũ có thể còn kỳ hạn ngoài tập. Chỉ chặn yêu cầu vay mới.
    if payload.term_months not in ALLOWED_TERMS or payload.term_months not in product.allowed_terms_months:
        return "TERM_NOT_ALLOWED", "Gói vay không hỗ trợ kỳ hạn này."
    return None


def preview(db: Session, product_id: UUID, payload: PreviewRequest) -> PreviewResponse:
    """Tính lịch dự kiến từ gói ACTIVE và ngày Việt Nam, không ghi dữ liệu."""
    product = product_by_id(db, product_id, active_only=True)
    rejection = product_rejection(product, payload)
    if rejection:
        raise ApiError(400, *rejection)
    start = business_date()
    try:
        schedule = calculate_installment_schedule(
            payload.requested_amount, payload.term_months, product.annual_interest_rate, start,
        )
    except ValueError as exc:
        raise ApiError(422, "INVALID_SCHEDULE", str(exc)) from exc
    return PreviewResponse(
        product_id=product_id, requested_amount=payload.requested_amount, term_months=payload.term_months,
        annual_interest_rate=product.annual_interest_rate, loan_start_date=start,
        total_interest=sum(row.interest_due for row in schedule),
        total_payable=sum(row.total_due for row in schedule), schedule=schedule,
    )


def has_active_loan(db: Session, user_id: UUID) -> bool:
    count = db.scalar(select(func.count()).select_from(Loan).where(Loan.user_id == user_id, Loan.status == "ACTIVE"))
    return count >= 1


def persist_rejection(db: Session, application: LoanApplication, code: str, reason: str) -> ApplicationResponse:
    application.status = "REJECTED"
    application.rejection_code = code
    application.rejection_reason = reason
    application.decided_at = utc_now()
    db.add(application)
    db.flush()
    result = ApplicationResponse.model_validate(application)
    db.commit()
    return result


def make_application(user_id: UUID, payload: ApplicationRequest, rate: Decimal) -> LoanApplication:
    return LoanApplication(
        user_id=user_id, product_id=payload.product_id, requested_amount=payload.requested_amount,
        term_months=payload.term_months, annual_interest_rate_snapshot=rate, status="PENDING",
    )


def active_limit_rejection(db: Session, application: LoanApplication) -> ApplicationResponse:
    return persist_rejection(db, application, "ACTIVE_LOAN_LIMIT", "Tài khoản đã có một khoản vay đang hoạt động.")


def violated_unique(exc: IntegrityError, constraint: str) -> bool:
    """Chỉ xử lý đúng unique violation của constraint/index đã biết."""
    original = exc.orig
    return getattr(original, "pgcode", None) == "23505" and original.diag.constraint_name == constraint


def submit_application(db: Session, user_id: UUID, payload: ApplicationRequest) -> ApplicationResponse:
    """Xét gói và giới hạn, rồi ghi application, loan, toàn bộ kỳ trong một commit."""
    # Khóa chia sẻ cho các đơn cùng gói, để Admin không đổi điều khoản giữa lúc xét và commit.
    product = db.scalar(select(LoanProduct).where(LoanProduct.id == payload.product_id).with_for_update(read=True))
    if product is None:
        raise ApiError(404, "PRODUCT_NOT_FOUND", "Không tìm thấy gói vay.")
    rate = product.annual_interest_rate
    application = make_application(user_id, payload, rate)
    rejection = product_rejection(product, payload)
    if rejection:
        return persist_rejection(db, application, *rejection)
    if has_active_loan(db, user_id):
        return active_limit_rejection(db, application)

    decided_at = utc_now()
    start = business_date(decided_at)
    try:
        schedule = calculate_installment_schedule(payload.requested_amount, payload.term_months, rate, start)
    except ValueError as exc:
        return persist_rejection(db, application, "INVALID_SCHEDULE", str(exc))

    try:
        loan = store_approved_loan(db, application, start, schedule, decided_at)
        response = approved_response(application, loan.id, schedule)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if not violated_unique(exc, "uq_active_loan_per_user"):
            raise
        rejected = make_application(user_id, payload, rate)
        return active_limit_rejection(db, rejected)
    except Exception:
        db.rollback()
        raise
    return response


def store_approved_loan(
    db: Session, application: LoanApplication, start: date, schedule: list[ScheduleRow], decided_at: datetime,
) -> Loan:
    """Caller sở hữu commit. Flush app và loan để lấy UUID cho các FK."""
    db.add(application)
    db.flush()
    loan = Loan(
        application_id=application.id, user_id=application.user_id, product_id=application.product_id,
        principal_amount=application.requested_amount, outstanding_principal=application.requested_amount,
        annual_interest_rate=application.annual_interest_rate_snapshot, term_months=application.term_months,
        loan_start_date=start, status="ACTIVE",
    )
    db.add(loan)
    db.flush()
    for row in schedule:
        db.add(Installment(loan_id=loan.id, status="UNPAID", **row.model_dump()))
    application.status = "APPROVED"
    application.decided_at = decided_at
    db.flush()
    return loan


def approved_response(application: LoanApplication, loan_id: UUID, schedule: list[ScheduleRow]) -> ApplicationResponse:
    summary = ApplicationSummary.model_validate(application)
    return ApplicationResponse(**summary.model_dump(), loan_id=loan_id, schedule=schedule)


def list_applications(db: Session, limit: int, offset: int, user_id: UUID | None = None) -> Page[ApplicationSummary]:
    query = select(LoanApplication)
    if user_id is not None:
        query = query.where(LoanApplication.user_id == user_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    query = query.order_by(LoanApplication.submitted_at.desc(), LoanApplication.id).offset(offset).limit(limit)
    items = [ApplicationSummary.model_validate(row) for row in db.scalars(query)]
    return Page(items=items, total=total, limit=limit, offset=offset)


def application_detail(db: Session, application_id: UUID, owner_id: UUID | None) -> ApplicationResponse:
    application = db.get(LoanApplication, application_id)
    if application is None or (owner_id is not None and application.user_id != owner_id):
        raise ApiError(404, "APPLICATION_NOT_FOUND", "Không tìm thấy đơn vay.")
    loan = db.scalar(select(Loan).where(Loan.application_id == application.id))
    if loan is None:
        return ApplicationResponse.model_validate(application)
    query = select(Installment).where(Installment.loan_id == loan.id).order_by(Installment.installment_number)
    schedule = [ScheduleRow.model_validate(row, from_attributes=True) for row in db.scalars(query)]
    return approved_response(application, loan.id, schedule)


def list_loans(db: Session, limit: int, offset: int, user_id: UUID | None = None) -> Page[LoanResponse]:
    query = select(Loan)
    if user_id is not None:
        query = query.where(Loan.user_id == user_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    query = query.order_by(Loan.created_at.desc(), Loan.id).offset(offset).limit(limit)
    items = [LoanResponse.model_validate(row) for row in db.scalars(query)]
    return Page(items=items, total=total, limit=limit, offset=offset)


def loan_detail(db: Session, loan_id: UUID, owner_id: UUID | None) -> Loan:
    loan = db.get(Loan, loan_id)
    if loan is None or (owner_id is not None and loan.user_id != owner_id):
        raise ApiError(404, "LOAN_NOT_FOUND", "Không tìm thấy khoản vay.")
    return loan


def installment_owner(db: Session, installment_id: UUID, owner_id: UUID | None) -> tuple[Installment, Loan]:
    query = select(Installment, Loan).join(Loan).where(Installment.id == installment_id)
    if owner_id is not None:
        query = query.where(Loan.user_id == owner_id)
    row = db.execute(query).one_or_none()
    if row is None:
        raise ApiError(404, "INSTALLMENT_NOT_FOUND", "Không tìm thấy kỳ trả góp.")
    return row.Installment, row.Loan


def mark_overdue(db: Session, loan_id: UUID, today: date) -> None:
    """Chỉ mở khóa ghi khi có kỳ quá hạn. Khóa loan rồi mới đổi các kỳ UNPAID."""
    overdue = (Installment.loan_id == loan_id, Installment.status == "UNPAID", Installment.due_date < today)
    if db.scalar(select(Installment.id).where(*overdue).limit(1)) is None:
        return
    db.execute(select(Loan.id).where(Loan.id == loan_id).with_for_update()).scalar_one()
    db.execute(update(Installment).where(*overdue).values(status="OVERDUE"))
    db.commit()


def is_payable(installment: Installment, loan: Loan, today: date) -> bool:
    return (
        loan.status == "ACTIVE" and installment.status in ("UNPAID", "OVERDUE")
        and installment.due_date <= today and loan.outstanding_principal >= installment.principal_due
    )


def installment_response(installment: Installment, loan: Loan, today: date) -> InstallmentResponse:
    schedule_row = ScheduleRow.model_validate(installment, from_attributes=True)
    return InstallmentResponse(
        **schedule_row.model_dump(), id=installment.id, loan_id=loan.id,
        principal_paid=installment.principal_paid, interest_paid=installment.interest_paid,
        status=installment.status, paid_at=installment.paid_at, is_payable=is_payable(installment, loan, today),
    )


def list_installments(db: Session, loan_id: UUID, owner_id: UUID | None, limit: int, offset: int) -> Page[InstallmentResponse]:
    loan = loan_detail(db, loan_id, owner_id)
    today = business_date()
    mark_overdue(db, loan_id, today)
    query = select(Installment).where(Installment.loan_id == loan_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    query = query.order_by(Installment.installment_number).offset(offset).limit(limit)
    items = [installment_response(row, loan, today) for row in db.scalars(query)]
    return Page(items=items, total=total, limit=limit, offset=offset)
