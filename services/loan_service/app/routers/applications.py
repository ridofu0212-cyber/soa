from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..dependencies import Actor, Limit, Offset, get_current_user, get_db, require_customer
from ..schemas import ApplicationRequest, ApplicationResponse, ApplicationSummary, ErrorResponse, Page
from ..services import loan_service, user_client

router = APIRouter(
    prefix="/api/v1/loan-applications", tags=["Applications"],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 422, 500, 503)},
)


@router.post("", status_code=201, response_model=ApplicationResponse)
def submit(payload: ApplicationRequest, request: Request,
           actor: Actor = Depends(require_customer), db: Session = Depends(get_db)):
    """Xác minh trạng thái User trước rồi lưu đơn APPROVED hoặc REJECTED."""
    user_client.require_verified_account(actor.user_id, request.state.request_id)
    return loan_service.submit_application(db, actor.user_id, payload)


@router.get("", response_model=Page[ApplicationSummary])
def applications(actor: Actor = Depends(require_customer), db: Session = Depends(get_db),
                 limit: Limit = 20, offset: Offset = 0):
    """Liệt kê đơn của Customer hiện tại."""
    return loan_service.list_applications(db, limit, offset, actor.user_id)


@router.get("/{application_id}", response_model=ApplicationResponse)
def detail(application_id: UUID, actor: Actor = Depends(get_current_user), db: Session = Depends(get_db)):
    """Owner hoặc Admin xem chi tiết đơn và lịch đã lưu nếu được duyệt."""
    owner_id = actor.user_id if actor.role == "CUSTOMER" else None
    return loan_service.application_detail(db, application_id, owner_id)
