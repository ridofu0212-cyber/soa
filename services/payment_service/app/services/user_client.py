import os
from uuid import UUID

import httpx

from ..errors import ApiError


def headers(request_id: str) -> dict[str, str]:
    return {"X-Internal-Token": os.environ["INTERNAL_TOKEN"], "X-Request-ID": request_id}


def verified_email(user_id: UUID, request_id: str) -> str:
    """User xác minh trạng thái hiện tại và cung cấp địa chỉ nhận OTP."""
    url = os.getenv("USER_SERVICE_URL", "http://user-service:8000")
    unavailable = ApiError(503, "USER_SERVICE_UNAVAILABLE", "Chưa xác nhận được tài khoản.")
    try:
        response = httpx.get(f"{url}/api/v1/internal/users/{user_id}/verified-email",
                             headers=headers(request_id), timeout=5, trust_env=False)
        body = response.json()
        if response.status_code == 200 and UUID(body["user_id"]) == user_id:
            email = body["email"]
            if isinstance(email, str) and "@" in email and not any(ch in email for ch in "\r\n"):
                return email
        code = body.get("error", {}).get("code")
        if response.status_code == 403 and code in ("EMAIL_NOT_VERIFIED", "ACCOUNT_INACTIVE"):
            raise ApiError(403, code, "Tài khoản chưa đủ điều kiện thanh toán.")
        if response.status_code == 404 and code == "USER_NOT_FOUND":
            raise ApiError(403, "ACCOUNT_NOT_ELIGIBLE", "Tài khoản không đủ điều kiện.")
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise unavailable from exc
    raise unavailable
