from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey
from sqlalchemy import Index, Numeric, String, Text, UniqueConstraint, Uuid, func, text, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Metadata riêng của Loan DB."""


class LoanProduct(Base):
    __tablename__ = "loan_products"
    __table_args__ = (
        CheckConstraint("min_amount > 0 AND max_amount >= min_amount", name="ck_product_amount_range"),
        CheckConstraint("annual_interest_rate >= 0 AND annual_interest_rate < 10000", name="ck_product_rate"),
        CheckConstraint(
            """CASE WHEN jsonb_typeof(allowed_terms_months) = 'array' THEN
                jsonb_array_length(allowed_terms_months) > 0
                AND NOT jsonb_path_exists(allowed_terms_months, '$[*] ? (@.type() != "number" || @ < 1 || @ != @.floor() || @ > 2147483647)')
            ELSE false END""",
            name="ck_product_terms",
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(150))
    min_amount: Mapped[int] = mapped_column(BigInteger)
    max_amount: Mapped[int] = mapped_column(BigInteger)
    annual_interest_rate: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    allowed_terms_months: Mapped[list[int]] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=utc_now)


class LoanApplication(Base):
    __tablename__ = "loan_applications"
    __table_args__ = (
        CheckConstraint("requested_amount > 0 AND term_months > 0", name="ck_application_terms"),
        CheckConstraint("annual_interest_rate_snapshot >= 0 AND annual_interest_rate_snapshot < 10000", name="ck_application_rate"),
        CheckConstraint("status IN ('PENDING', 'APPROVED', 'REJECTED')", name="ck_application_status"),
        Index("ix_loan_applications_user_id", "user_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid)
    product_id: Mapped[UUID] = mapped_column(ForeignKey("loan_products.id"))
    requested_amount: Mapped[int] = mapped_column(BigInteger)
    term_months: Mapped[int]
    annual_interest_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    status: Mapped[str] = mapped_column(String(32))
    rejection_code: Mapped[str | None] = mapped_column(String(64))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Loan(Base):
    __tablename__ = "loans"
    __table_args__ = (
        UniqueConstraint("application_id", name="uq_loan_application"),
        CheckConstraint("principal_amount > 0 AND term_months > 0", name="ck_loan_terms"),
        CheckConstraint("annual_interest_rate >= 0 AND annual_interest_rate < 10000", name="ck_loan_rate"),
        CheckConstraint("outstanding_principal >= 0", name="ck_loan_outstanding"),
        CheckConstraint("status IN ('ACTIVE', 'CLOSED')", name="ck_loan_status"),
        Index("uq_active_loan_per_user", "user_id", unique=True, postgresql_where=text("status = 'ACTIVE'")),
        Index("ix_loans_user_id", "user_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    application_id: Mapped[UUID] = mapped_column(ForeignKey("loan_applications.id"))
    user_id: Mapped[UUID] = mapped_column(Uuid)
    product_id: Mapped[UUID] = mapped_column(ForeignKey("loan_products.id"))
    principal_amount: Mapped[int] = mapped_column(BigInteger)
    annual_interest_rate: Mapped[Decimal] = mapped_column(Numeric(10, 6))
    term_months: Mapped[int]
    loan_start_date: Mapped[date] = mapped_column(Date)
    outstanding_principal: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Installment(Base):
    __tablename__ = "installments"
    __table_args__ = (
        UniqueConstraint("loan_id", "installment_number", name="uq_loan_installment_number"),
        CheckConstraint("installment_number > 0 AND opening_principal >= 0", name="ck_installment_opening"),
        CheckConstraint("principal_due >= 0 AND interest_due >= 0 AND total_due = principal_due + interest_due",
                        name="ck_installment_due"),
        CheckConstraint("principal_paid BETWEEN 0 AND principal_due AND interest_paid BETWEEN 0 AND interest_due",
                        name="ck_installment_paid"),
        CheckConstraint("status IN ('UNPAID', 'OVERDUE', 'PAID')", name="ck_installment_status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    loan_id: Mapped[UUID] = mapped_column(ForeignKey("loans.id"))
    installment_number: Mapped[int]
    due_date: Mapped[date] = mapped_column(Date)
    opening_principal: Mapped[int] = mapped_column(BigInteger)
    principal_due: Mapped[int] = mapped_column(BigInteger)
    interest_due: Mapped[int] = mapped_column(BigInteger)
    total_due: Mapped[int] = mapped_column(BigInteger)
    principal_paid: Mapped[int] = mapped_column(BigInteger, server_default="0")
    interest_paid: Mapped[int] = mapped_column(BigInteger, server_default="0")
    status: Mapped[str] = mapped_column(String(32))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SettlementOperation(Base):
    __tablename__ = "settlement_operations"
    __table_args__ = (
        UniqueConstraint("operation_id", name="uq_settlement_operation_id"),
        CheckConstraint("amount >= 0", name="ck_settlement_amount"),
        CheckConstraint("result_status = 'SUCCESS'", name="ck_settlement_result"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    operation_id: Mapped[UUID] = mapped_column(Uuid)
    installment_id: Mapped[UUID] = mapped_column(ForeignKey("installments.id"), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    result_status: Mapped[str] = mapped_column(String(32))
    result_snapshot: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
