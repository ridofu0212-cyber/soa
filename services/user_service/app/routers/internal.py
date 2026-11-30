from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import get_db, require_internal_token
from ..schemas import ErrorResponse, VerificationResponse, VerifiedEmailResponse
from ..services import auth_service

router = APIRouter(
    prefix="/api/v1/internal/users", tags=["Internal"],
    dependencies=[Depends(require_internal_token)],
    responses={code: {"model": ErrorResponse} for code in (403, 404, 422, 500, 503)},
)


@router.get("/{user_id}/verification", response_model=VerificationResponse)
def verification(user_id: UUID, db: Session = Depends(get_db)) -> VerificationResponse:
    """Loan đọc trạng thái và cờ xác minh hiện tại từ mạng nội bộ."""
    user = auth_service.get_account(db, user_id)
    return VerificationResponse(user_id=user.id, status=user.status, email_verified=user.email_verified)


@router.get("/{user_id}/verified-email", response_model=VerifiedEmailResponse)
def verified_email(user_id: UUID, db: Session = Depends(get_db)) -> VerifiedEmailResponse:
    """Payment lấy địa chỉ nhận OTP khi account đang ACTIVE và đã xác minh."""
    user = auth_service.get_account(db, user_id)
    auth_service.require_active_verified(user)
    return VerifiedEmailResponse(user_id=user.id, email=user.email)
