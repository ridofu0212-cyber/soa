import os
from uuid import UUID

import httpx
from pydantic import BaseModel, Field, StrictBool
from typing import Literal

from ..errors import ApiError
from .user_client import headers


class Installment(BaseModel):
    installment_id: UUID
    loan_id: UUID
    user_id: UUID
    total_due: int = Field(strict=True, gt=0)
    is_payable: StrictBool


class Snapshot(BaseModel):
    settlement_status: Literal["SUCCESS"]
    installment_status: Literal["PAID"]
    principal_paid: int = Field(strict=True, ge=0)
    interest_paid: int = Field(strict=True, ge=0)
    outstanding_principal: int = Field(strict=True, ge=0)


def installment_url(installment_id: UUID) -> str:
    base = os.getenv("LOAN_SERVICE_URL", "http://loan-service:8000")
    return f"{base}/api/v1/internal/installments/{installment_id}"


def payable(user_id: UUID, installment_id: UUID, request_id: str) -> Installment:
    """Loan quyết định is_payable. Payment chỉ đối chiếu identity, quyền và số tiền."""
    missing = ApiError(404, "INSTALLMENT_NOT_FOUND", "Không tìm thấy kỳ trả góp.")
    unavailable = ApiError(503, "LOAN_SERVICE_UNAVAILABLE", "Chưa đọc được kỳ trả góp.")
    try:
        response = httpx.get(installment_url(installment_id), headers=headers(request_id), timeout=5, trust_env=False)
        body = response.json()
        if response.status_code == 404 and body["error"]["code"] == "INSTALLMENT_NOT_FOUND":
            raise missing
        if response.status_code != 200:
            raise unavailable
        item = Installment.model_validate(body)
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
        raise unavailable from exc
    if item.installment_id != installment_id:
        raise unavailable
    if item.user_id != user_id:
        raise missing
    if not item.is_payable:
        raise ApiError(409, "INSTALLMENT_NOT_PAYABLE", "Kỳ chưa thể thanh toán.")
    return item


REJECTIONS = {
    (404, "INSTALLMENT_NOT_FOUND"), (409, "INSTALLMENT_ALREADY_PAID"),
    (409, "INSTALLMENT_NOT_PAYABLE"), (409, "INSUFFICIENT_OUTSTANDING_PRINCIPAL"),
    (400, "INSTALLMENT_NOT_DUE"), (400, "SETTLEMENT_AMOUNT_MISMATCH"),
}


def settle(installment_id: UUID, payload: dict, request_id: str) -> tuple[str, str | None]:
    """Chỉ kết luận khi Loan trả đúng contract. Không lưu nội dung lỗi thô."""
    try:
        response = httpx.post(installment_url(installment_id) + "/settlements", json=payload,
                              headers=headers(request_id), timeout=5, trust_env=False)
        body = response.json()
        if response.status_code in (200, 201):
            snapshot = Snapshot.model_validate(body)
            if snapshot.principal_paid + snapshot.interest_paid == payload["amount"]:
                return "SUCCESS", None
        elif isinstance(body, dict) and isinstance(body.get("error"), dict):
            code = body["error"].get("code")
            if isinstance(code, str) and (response.status_code, code) in REJECTIONS:
                return "FAILED", code
    except (httpx.HTTPError, ValueError):
        pass
    return "UNKNOWN", "LOAN_RESULT_UNKNOWN"
