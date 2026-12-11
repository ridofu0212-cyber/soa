from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint, false
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class PaymentOtp(Base):
    __tablename__ = "payment_otps"
    __table_args__ = (
        CheckConstraint("attempts >= 0"),
        CheckConstraint("(authorization_token IS NULL AND authorization_expires_at IS NULL) OR "
                        "(authorization_token IS NOT NULL AND authorization_expires_at IS NOT NULL AND consumed)"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    installment_id: Mapped[UUID]
    otp_hash: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    consumed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    authorization_token: Mapped[UUID | None] = mapped_column(unique=True)
    authorization_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PaymentTransaction(Base):
    __tablename__ = "payment_transactions"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_payment_user_key"),
        CheckConstraint("status IN ('PENDING','SUCCESS','FAILED','REQUIRES_RECONCILIATION')"),
        CheckConstraint("amount > 0"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID]
    loan_id: Mapped[UUID]
    installment_id: Mapped[UUID]
    operation_id: Mapped[UUID] = mapped_column(unique=True, default=uuid4)
    idempotency_key: Mapped[str] = mapped_column(String(64))
    request_fingerprint: Mapped[str] = mapped_column(String(64))
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    failure_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PaymentAttempt(Base):
    __tablename__ = "payment_attempts"
    __table_args__ = (UniqueConstraint("transaction_id", "attempt_number"), CheckConstraint("attempt_number > 0"))
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    transaction_id: Mapped[UUID] = mapped_column(ForeignKey("payment_transactions.id"))
    attempt_number: Mapped[int]
    outcome: Mapped[str] = mapped_column(String(32))
    error_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
