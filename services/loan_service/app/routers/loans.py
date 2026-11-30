from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import Actor, Limit, Offset, get_current_user, get_db, require_customer
from ..schemas import ErrorResponse, InstallmentResponse, LoanResponse, Page
from ..services import loan_service
from ..services.schedule import business_date

router = APIRouter(
    prefix="/api/v1", tags=["Loans and installments"],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 422, 500, 503)},
)


@router.get("/loans", response_model=Page[LoanResponse])
def loans(actor: Actor = Depends(require_customer), db: Session = Depends(get_db),
          limit: Limit = 20, offset: Offset = 0):
    """Liệt kê khoản vay của Customer hiện tại."""
    return loan_service.list_loans(db, limit, offset, actor.user_id)


@router.get("/loans/{loan_id}", response_model=LoanResponse)
def detail(loan_id: UUID, actor: Actor = Depends(get_current_user), db: Session = Depends(get_db)):
    """Owner hoặc Admin xem chi tiết khoản vay."""
    owner_id = actor.user_id if actor.role == "CUSTOMER" else None
    return loan_service.loan_detail(db, loan_id, owner_id)


@router.get("/loans/{loan_id}/installments", response_model=Page[InstallmentResponse])
def installments(loan_id: UUID, actor: Actor = Depends(get_current_user), db: Session = Depends(get_db),
                 limit: Limit = 20, offset: Offset = 0):
    """Owner hoặc Admin xem các kỳ, sắp theo số thứ tự kỳ."""
    owner_id = actor.user_id if actor.role == "CUSTOMER" else None
    return loan_service.list_installments(db, loan_id, owner_id, limit, offset)


@router.get("/installments/{installment_id}", response_model=InstallmentResponse)
def installment(installment_id: UUID, actor: Actor = Depends(get_current_user), db: Session = Depends(get_db)):
    """Owner hoặc Admin xem một kỳ."""
    owner_id = actor.user_id if actor.role == "CUSTOMER" else None
    installment_row, loan = loan_service.installment_owner(db, installment_id, owner_id)
    today = business_date()
    loan_service.mark_overdue(db, loan.id, today)
    return loan_service.installment_response(installment_row, loan, today)
