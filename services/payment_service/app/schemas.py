from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    service: str
    status: Literal["ok"]
    database: Literal["ok"]



class OtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    installment_id: UUID


class VerifyRequest(OtpRequest):
    challenge_id: UUID
    otp: str = Field(pattern=r"^[0-9]{6}$", min_length=6, max_length=6)


class TransactionRequest(OtpRequest):
    payment_authorization: UUID


class Challenge(BaseModel):
    challenge_id: UUID
    expires_at: datetime


class Authorization(BaseModel):
    payment_authorization: UUID
    authorization_expires_at: datetime


class Transaction(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    loan_id: UUID
    installment_id: UUID
    operation_id: UUID
    amount: int
    status: Literal["PENDING", "SUCCESS", "FAILED", "REQUIRES_RECONCILIATION"]
    failure_code: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class History(BaseModel):
    items: list[Transaction]
    total: int
    limit: int
    offset: int


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: dict
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorInfo
