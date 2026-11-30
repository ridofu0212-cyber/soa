import os
from collections.abc import Iterator
from typing import Annotated
from dataclasses import dataclass
from hmac import compare_digest
from uuid import UUID

from fastapi import Depends, Query
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from jose import JWTError, jwt

from sqlalchemy.orm import Session

from .database import SessionLocal
from .errors import ApiError
from .models import utc_now

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
internal_header = APIKeyHeader(name="X-Internal-Token", auto_error=False)
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2**31 - 1)]


@dataclass(frozen=True)
class Actor:
    user_id: UUID
    role: str


def get_db() -> Iterator[Session]:
    """Mỗi request mượn một session. Khi ra khỏi with, trả kết nối về pool."""
    with SessionLocal() as session:
        yield session


def get_current_user(token: str | None = Depends(oauth2_scheme)) -> Actor:
    """Tin subject/role đã ký bởi User Service, kiểm claims trước khi truy vấn Loan."""
    error = ApiError(401, "INVALID_TOKEN", "Access token thiếu hoặc không hợp lệ.",
                     headers={"WWW-Authenticate": "Bearer"})
    if token is None:
        raise error
    try:
        claims = jwt.decode(token, os.environ["JWT_SECRET_KEY"], algorithms=["HS256"],
                            options={"require_sub": True, "require_iat": True, "require_exp": True})
        user_id = UUID(claims["sub"])
    except (JWTError, KeyError, TypeError, ValueError, OverflowError) as exc:
        raise error from exc

    role = claims.get("role")
    issued_at, expires_at = claims["iat"], claims["exp"]
    now = int(utc_now().timestamp())
    if role not in ("CUSTOMER", "ADMIN") or type(issued_at) is not int or type(expires_at) is not int:
        raise error
    if issued_at > now or expires_at <= now or expires_at - issued_at != 3600:
        raise error
    return Actor(user_id, role)


def require_customer(actor: Actor = Depends(get_current_user)) -> Actor:
    if actor.role != "CUSTOMER":
        raise ApiError(403, "CUSTOMER_REQUIRED", "Thao tác yêu cầu quyền Customer.")
    return actor


def require_admin(actor: Actor = Depends(get_current_user)) -> Actor:
    if actor.role != "ADMIN":
        raise ApiError(403, "ADMIN_REQUIRED", "Thao tác yêu cầu quyền Admin.")
    return actor


def require_internal_token(token: str | None = Depends(internal_header)) -> None:
    """Đối chiếu secret nội bộ riêng trong private network."""
    if token is None or not compare_digest(token.encode(), os.environ["INTERNAL_TOKEN"].encode()):
        raise ApiError(403, "INVALID_INTERNAL_TOKEN", "Yêu cầu token nội bộ hợp lệ.")
