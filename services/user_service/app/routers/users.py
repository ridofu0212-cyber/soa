from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import get_db, require_customer
from ..models import User
from ..schemas import ErrorResponse, ProfilePatchRequest, ProfileResponse
from ..services import auth_service

router = APIRouter(
    prefix="/api/v1/users", tags=["Profile"],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 422, 500, 503)},
)


@router.get("/me", response_model=ProfileResponse)
def read_me(user: User = Depends(require_customer), db: Session = Depends(get_db)) -> ProfileResponse:
    """Xem hồ sơ của Customer xác định từ bearer token."""
    profile = auth_service.get_profile(db, user.id)
    return auth_service.profile_response(user, profile)


@router.patch("/me", response_model=ProfileResponse)
def patch_me(
    payload: ProfilePatchRequest,
    user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Sửa các trường hồ sơ được phép của chính Customer đang đăng nhập."""
    return auth_service.update_profile(db, user, payload)
