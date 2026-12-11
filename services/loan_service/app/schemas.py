from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, field_validator

MAX_VND = 2**63 - 1
PositiveMoney = Annotated[int, Field(strict=True, gt=0, le=MAX_VND)]
ALLOWED_TERMS = (3, 6, 12)
Term = Annotated[int, Field(strict=True, gt=0, le=2**31 - 1)]
Rate = Annotated[Decimal, Field(ge=0, lt=10_000, max_digits=10, decimal_places=6)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150, pattern=r"^[^\x00-\x1f\x7f]+$")]
InstallmentStatus = Literal["UNPAID", "OVERDUE", "PAID"]
LoanStatus = Literal["ACTIVE", "CLOSED"]
Item = TypeVar("Item")


class HealthResponse(BaseModel):
    service: str
    status: Literal["ok"]
    database: Literal["ok"]


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: dict
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorInfo


class Page(BaseModel, Generic[Item]):
    items: list[Item]
    total: int
    limit: int
    offset: int


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    min_amount: PositiveMoney
    max_amount: PositiveMoney
    annual_interest_rate: Rate
    allowed_terms_months: Annotated[list[Term], Field(min_length=1)]
    is_active: StrictBool = True

    @field_validator("annual_interest_rate", mode="before")
    @classmethod
    def decimal_string(cls, value):
        if not isinstance(value, str):
            raise ValueError("Lãi suất phải là chuỗi Decimal.")
        return value

    @field_validator("allowed_terms_months")
    @classmethod
    def validate_product_terms(cls, value: list[int]) -> list[int]:
        if len(value) != len(set(value)):
            raise ValueError("Kỳ hạn không được trùng.")
        if any(term not in ALLOWED_TERMS for term in value):
            raise ValueError("Kỳ hạn phải thuộc 3, 6, 12 tháng.")
        return value


class ProductPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    min_amount: PositiveMoney | None = None
    max_amount: PositiveMoney | None = None
    annual_interest_rate: Rate | None = None
    allowed_terms_months: Annotated[list[Term], Field(min_length=1)] | None = None
    is_active: StrictBool | None = None

    @field_validator("*", mode="before")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Bỏ qua trường để giữ giá trị hiện tại.")
        return value

    @field_validator("annual_interest_rate", mode="before")
    @classmethod
    def decimal_string(cls, value):
        return ProductCreate.decimal_string(value)

    @field_validator("allowed_terms_months")
    @classmethod
    def validate_product_terms(cls, value: list[int]) -> list[int]:
        return ProductCreate.validate_product_terms(value)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    min_amount: int
    max_amount: int
    annual_interest_rate: Decimal
    allowed_terms_months: list[int]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requested_amount: PositiveMoney
    term_months: Term


class ApplicationRequest(PreviewRequest):
    product_id: UUID


class ScheduleRow(BaseModel):
    installment_number: int
    due_date: date
    opening_principal: int
    principal_due: int
    interest_due: int
    total_due: int


class PreviewResponse(BaseModel):
    product_id: UUID
    requested_amount: int
    term_months: int
    annual_interest_rate: Decimal
    loan_start_date: date
    total_interest: int
    total_payable: int
    schedule: list[ScheduleRow]


class ApplicationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    product_id: UUID
    requested_amount: int
    term_months: int
    annual_interest_rate_snapshot: Decimal
    status: Literal["PENDING", "APPROVED", "REJECTED"]
    rejection_code: str | None
    rejection_reason: str | None
    submitted_at: datetime
    decided_at: datetime | None


class ApplicationResponse(ApplicationSummary):
    loan_id: UUID | None = None
    schedule: list[ScheduleRow] | None = None


class LoanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    application_id: UUID
    product_id: UUID
    user_id: UUID
    principal_amount: int
    annual_interest_rate: Decimal
    term_months: int
    loan_start_date: date
    outstanding_principal: int
    status: LoanStatus
    created_at: datetime


class InstallmentResponse(ScheduleRow):
    id: UUID
    loan_id: UUID
    principal_paid: int
    interest_paid: int
    status: InstallmentStatus
    paid_at: datetime | None
    is_payable: bool


class InternalInstallmentResponse(BaseModel):
    installment_id: UUID
    loan_id: UUID
    user_id: UUID
    loan_status: LoanStatus
    status: InstallmentStatus
    due_date: date
    principal_due: int
    interest_due: int
    total_due: int
    is_payable: bool


class SettlementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: UUID
    user_id: UUID
    amount: Annotated[int, Field(strict=True, ge=0, le=MAX_VND)]
    payment_transaction_id: UUID


class SettlementResponse(BaseModel):
    settlement_status: Literal["SUCCESS"]
    installment_status: Literal["PAID"]
    principal_paid: int
    interest_paid: int
    outstanding_principal: int


class AccountVerification(BaseModel):
    user_id: UUID
    status: Literal["ACTIVE", "INACTIVE"]
    email_verified: StrictBool
