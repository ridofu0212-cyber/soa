from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError, logger
from ..models import Installment, Loan, SettlementOperation, utc_now
from ..schemas import InternalInstallmentResponse, SettlementRequest, SettlementResponse
from .loan_service import installment_owner, is_payable, mark_overdue, violated_unique
from .schedule import business_date


def read_internal_installment(db: Session, installment_id: UUID) -> InternalInstallmentResponse:
    """Trả owner, số tiền chuẩn và eligibility cho Payment đọc lại trước settle."""
    installment, loan = installment_owner(db, installment_id, None)
    today = business_date()
    mark_overdue(db, loan.id, today)
    return InternalInstallmentResponse(
        installment_id=installment.id, loan_id=loan.id, user_id=loan.user_id,
        loan_status=loan.status, status=installment.status, due_date=installment.due_date,
        principal_due=installment.principal_due, interest_due=installment.interest_due,
        total_due=installment.total_due, is_payable=is_payable(installment, loan, today),
    )


def replay_result(operation: SettlementOperation, identity: dict) -> SettlementResponse:
    """Trả snapshot của chính operation cũ kể cả sau khi dư nợ tiếp tục thay đổi."""
    if operation.result_snapshot["request"] != identity:
        raise ApiError(409, "OPERATION_ID_CONFLICT", "Operation ID đã được dùng cho yêu cầu khác.")
    return SettlementResponse.model_validate(operation.result_snapshot["result"])


def get_operation(db: Session, operation_id: UUID) -> SettlementOperation | None:
    return db.scalar(select(SettlementOperation).where(SettlementOperation.operation_id == operation_id))


def settle(db: Session, installment_id: UUID, payload: SettlementRequest, request_id: str) -> tuple[SettlementResponse, bool]:
    """Khóa loan rồi kỳ. Ghi PAID, dư nợ và snapshot trong cùng một commit."""
    identity = {
        "user_id": str(payload.user_id), "installment_id": str(installment_id),
        "payment_transaction_id": str(payload.payment_transaction_id), "amount": payload.amount,
    }
    logger.info("service=loan request_id=%s operation_id=%s action=settle", request_id, payload.operation_id)
    try:
        # Kiểm tra operation đã commit trước cả khi tra resource mới. ID cũ khác payload luôn conflict.
        operation = get_operation(db, payload.operation_id)
        if operation is not None:
            result = replay_result(operation, identity)
            db.rollback()
            return result, True

        loan_id = db.scalar(select(Installment.loan_id).where(Installment.id == installment_id))
        if loan_id is None:
            raise ApiError(404, "INSTALLMENT_NOT_FOUND", "Không tìm thấy kỳ trả góp.")
        loan = db.execute(select(Loan).where(Loan.id == loan_id).with_for_update()).scalar_one()
        installment = db.execute(
            select(Installment).where(Installment.id == installment_id).with_for_update()
        ).scalar_one()

        # Cùng loan có thể vừa commit operation trong lúc request này chờ lock.
        operation = get_operation(db, payload.operation_id)
        if operation is not None:
            result = replay_result(operation, identity)
            db.rollback()
            return result, True

        if loan.user_id != payload.user_id:
            raise ApiError(404, "INSTALLMENT_NOT_FOUND", "Không tìm thấy kỳ trả góp.")
        if installment.status == "PAID":
            raise ApiError(409, "INSTALLMENT_ALREADY_PAID", "Kỳ đã được thanh toán.")
        if loan.status != "ACTIVE" or installment.status not in ("UNPAID", "OVERDUE"):
            raise ApiError(409, "INSTALLMENT_NOT_PAYABLE", "Kỳ hoặc khoản vay không còn được thanh toán.")

        now = utc_now()
        today = business_date(now)
        if installment.due_date > today:
            raise ApiError(400, "INSTALLMENT_NOT_DUE", "Kỳ chưa đến hạn.")
        if payload.amount != installment.total_due:
            raise ApiError(400, "SETTLEMENT_AMOUNT_MISMATCH", "Số tiền phải bằng tổng đến hạn.")
        if loan.outstanding_principal < installment.principal_due:
            raise ApiError(409, "INSUFFICIENT_OUTSTANDING_PRINCIPAL", "Dư nợ gốc không đủ để quyết toán kỳ.")

        installment.principal_paid = installment.principal_due
        installment.interest_paid = installment.interest_due
        installment.paid_at = now
        installment.status = "PAID"
        loan.outstanding_principal -= installment.principal_due
        db.flush()

        unpaid_count = db.scalar(select(func.count()).select_from(Installment).where(
            Installment.loan_id == loan.id, Installment.status != "PAID",
        ))
        if loan.outstanding_principal == 0 and unpaid_count == 0:
            loan.status = "CLOSED"

        result = SettlementResponse(
            settlement_status="SUCCESS", installment_status="PAID", principal_paid=installment.principal_paid,
            interest_paid=installment.interest_paid, outstanding_principal=loan.outstanding_principal,
        )
        db.add(SettlementOperation(
            operation_id=payload.operation_id, installment_id=installment.id, amount=payload.amount,
            result_status="SUCCESS", result_snapshot={"request": identity, "result": result.model_dump()},
        ))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if not violated_unique(exc, "uq_settlement_operation_id"):
            raise
        # Hai loan khác nhau không chung row lock. Unique operation ID là lớp bảo vệ cuối.
        operation = get_operation(db, payload.operation_id)
        if operation is None:
            raise
        result = replay_result(operation, identity)
        db.rollback()
        return result, True
    except Exception:
        db.rollback()
        raise
    return result, False
