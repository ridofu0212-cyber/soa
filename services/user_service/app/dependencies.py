import os
from hmac import compare_digest
from collections.abc import Iterator

from fastapi import Depends
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import SessionLocal
from .errors import ApiError
from .models import User
from .security import decode_access_token, invalid_token
from .services.auth_service import require_active_verified

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
internal_token_header = APIKeyHeader(name="X-Internal-Token", auto_error=False)


def get_db() -> Iterator[Session]:
    """Mỗi request mượn một session. Khi ra khỏi with, trả kết nối về pool."""
    with SessionLocal() as session:
        yield session


def get_current_user(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Xác minh bearer token, sau đó dùng DB để kiểm tra role và trạng thái hiện tại."""
    if token is None:
        raise invalid_token()
    user_id, role = decode_access_token(token)
    user = db.get(User, user_id)
    if user is None or user.role != role:
        raise invalid_token()
    require_active_verified(user)
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Dùng cho các route cần phân quyền ADMIN."""
    if user.role != "ADMIN":
        raise ApiError(403, "ADMIN_REQUIRED", "Thao tác yêu cầu quyền Admin.")
    return user


def require_customer(user: User = Depends(get_current_user)) -> User:
    if user.role != "CUSTOMER":
        raise ApiError(403, "CUSTOMER_REQUIRED", "Thao tác yêu cầu quyền Customer.")
    return user


def require_internal_token(token: str | None = Depends(internal_token_header)) -> None:
    """Dùng token nội bộ riêng để xác thực service gọi trực tiếp trên private network."""
    if token is None or not compare_digest(token.encode(), os.environ["INTERNAL_TOKEN"].encode()):
        raise ApiError(403, "INVALID_INTERNAL_TOKEN", "Yêu cầu token nội bộ hợp lệ.")
