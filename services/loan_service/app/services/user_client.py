import os
from uuid import UUID

import httpx

from ..errors import ApiError
from ..schemas import AccountVerification


def require_verified_account(user_id: UUID, request_id: str) -> None:
    """Đọc trạng thái hiện tại qua HTTP trước khi Loan bắt đầu transaction."""
    service_url = os.getenv("USER_SERVICE_URL", "http://user-service:8000")
    headers = {"X-Internal-Token": os.environ["INTERNAL_TOKEN"], "X-Request-ID": request_id}
    try:
        with httpx.Client(base_url=service_url, timeout=5.0, trust_env=False) as client:
            response = client.get(f"/api/v1/internal/users/{user_id}/verification", headers=headers)
        if response.status_code == 404:
            if response.json().get("error", {}).get("code") == "USER_NOT_FOUND":
                raise ApiError(403, "ACCOUNT_NOT_ELIGIBLE", "Tài khoản không đủ điều kiện.")
        response.raise_for_status()
        account = AccountVerification.model_validate(response.json())
        if account.user_id != user_id:
            raise ValueError("User Service trả về sai subject.")
    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        raise ApiError(503, "USER_SERVICE_UNAVAILABLE", "Chưa xác minh được tài khoản từ User Service.") from exc

    if account.status != "ACTIVE":
        raise ApiError(403, "ACCOUNT_INACTIVE", "Tài khoản không hoạt động.")
    if not account.email_verified:
        raise ApiError(403, "EMAIL_NOT_VERIFIED", "Email chưa được xác minh.")
