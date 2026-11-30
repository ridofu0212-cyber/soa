import os
from datetime import timedelta
from uuid import UUID

from jose import JWTError, jwt
from pwdlib import PasswordHash

from .errors import ApiError
from .models import utc_now

password_hash = PasswordHash.recommended()
# Cùng chi phí Argon2 khi email không có account và khi mật khẩu của account sai.
DUMMY_PASSWORD_HASH = password_hash.hash("dummy-password-for-timing")
JWT_ALGORITHM = "HS256"
JWT_EXPIRES = timedelta(minutes=60)


def create_access_token(user_id: UUID, role: str) -> str:
    """Dùng UUID và role từ DB, đặt iat/exp theo UTC rồi ký HS256."""
    issued_at = utc_now()
    expires_at = issued_at + JWT_EXPIRES
    claims = {
        "sub": str(user_id),
        "role": role,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(claims, os.environ["JWT_SECRET_KEY"], algorithm=JWT_ALGORITHM)


def invalid_credentials() -> ApiError:
    return ApiError(
        401, "INVALID_CREDENTIALS", "Email hoặc mật khẩu không hợp lệ.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def invalid_token() -> ApiError:
    return ApiError(
        401, "INVALID_TOKEN", "Access token thiếu, không hợp lệ hoặc đã hết hạn.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def decode_access_token(token: str) -> tuple[UUID, str]:
    """Kiểm tra chữ ký, thuật toán, các claim bắt buộc và thời hạn trước khi dùng sub."""
    try:
        claims = jwt.decode(
            token,
            os.environ["JWT_SECRET_KEY"],
            algorithms=[JWT_ALGORITHM],
            options={"require_sub": True, "require_exp": True, "require_iat": True},
        )
        user_id = UUID(claims["sub"])
    except (JWTError, ValueError, TypeError, KeyError, OverflowError) as exc:
        raise invalid_token() from exc

    role = claims.get("role")
    issued_at = claims["iat"]
    expires_at = claims["exp"]
    now = int(utc_now().timestamp())
    if role not in ("CUSTOMER", "ADMIN"):
        raise invalid_token()
    if type(issued_at) is not int or type(expires_at) is not int:
        raise invalid_token()
    if issued_at > now or expires_at <= now or expires_at - issued_at != int(JWT_EXPIRES.total_seconds()):
        raise invalid_token()
    return user_id, role
