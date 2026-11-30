import hashlib
import json
from time import sleep
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import PaymentAttempt, PaymentOtp, PaymentTransaction, utc_now
from ..schemas import History, Transaction, TransactionRequest
from . import loan_client, user_client

TERMINAL = ("SUCCESS", "FAILED")


def fingerprint(user_id: UUID, payload: TransactionRequest) -> str:
    canonical = json.dumps({"user_id": str(user_id), **payload.model_dump(mode="json")},
                           sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def existing(db: Session, user_id: UUID, key: UUID, digest: str) -> UUID | None:
    row = db.execute(select(PaymentTransaction.id, PaymentTransaction.request_fingerprint).where(
        PaymentTransaction.user_id == user_id, PaymentTransaction.idempotency_key == str(key))).one_or_none()
    if row and row.request_fingerprint != digest:
        raise ApiError(409, "IDEMPOTENCY_KEY_CONFLICT", "Key đã gắn với yêu cầu thanh toán khác.")
    return row.id if row else None


def reserve(db: Session, user_id: UUID, key: UUID, payload: TransactionRequest, trace: str) -> tuple[UUID, bool]:
    """Tra key trước HTTP. Vé và giao dịch PENDING thay đổi cùng một commit."""
    digest = fingerprint(user_id, payload)
    with db.begin():
        found = existing(db, user_id, key, digest)
    if found:
        return found, False

    try:
        user_client.verified_email(user_id, trace)
        item = loan_client.payable(user_id, payload.installment_id, trace)
    except ApiError:
        # Một request song song có thể đã commit và vừa trả xong kỳ này.
        with db.begin():
            found = existing(db, user_id, key, digest)
        if found:
            return found, False
        raise
    try:
        with db.begin():
            ticket = db.scalar(select(PaymentOtp).where(
                PaymentOtp.authorization_token == payload.payment_authorization,
                PaymentOtp.user_id == user_id, PaymentOtp.installment_id == item.installment_id,
            ).with_for_update())
            found = existing(db, user_id, key, digest)
            if found:
                return found, False
            if ticket is None or not ticket.consumed or ticket.authorization_expires_at <= utc_now():
                raise ApiError(409, "INVALID_PAYMENT_AUTHORIZATION", "Vé sai, hết hạn hoặc đã dùng.")
            ticket.authorization_token = ticket.authorization_expires_at = None
            row = PaymentTransaction(user_id=user_id, loan_id=item.loan_id, installment_id=item.installment_id,
                                     idempotency_key=str(key), request_fingerprint=digest, amount=item.total_due)
            db.add(row)
            db.flush()
            return row.id, True
    except IntegrityError as exc:
        # Hai vé khác nhau vẫn có thể tranh cùng user/key. Context đã rollback vé.
        if (getattr(exc.orig, "pgcode", None) != "23505" or
                getattr(getattr(exc.orig, "diag", None), "constraint_name", None) != "uq_payment_user_key"):
            raise
        with db.begin():
            found = existing(db, user_id, key, digest)
        if found is None:
            raise
        return found, False


def process_payment(db: Session, tx_id: UUID, trace: str) -> Transaction:
    """Mỗi lượt tối đa hai HTTP. Chụp dữ liệu dưới khóa rồi commit trước khi gọi Loan."""
    for index in range(2):
        with db.begin():
            row = db.get(PaymentTransaction, tx_id, with_for_update=True)
            if row is None:
                raise ApiError(404, "TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch.")
            if row.status in TERMINAL:
                return Transaction.model_validate(row)
            last = db.scalar(select(func.max(PaymentAttempt.attempt_number)).where(
                PaymentAttempt.transaction_id == tx_id))
            number = (last or 0) + 1
            attempt = PaymentAttempt(transaction_id=tx_id, attempt_number=number, outcome="STARTED")
            db.add(attempt)
            db.flush()
            attempt_id = attempt.id
            installment_id = row.installment_id
            payload = {"operation_id": str(row.operation_id), "amount": row.amount,
                       "user_id": str(row.user_id), "payment_transaction_id": str(tx_id)}

        outcome, error = loan_client.settle(installment_id, payload, trace)
        with db.begin():
            row = db.get(PaymentTransaction, tx_id, with_for_update=True)
            attempt = db.get(PaymentAttempt, attempt_id)
            attempt.outcome, attempt.error_summary = outcome, error
            if row.status not in TERMINAL:
                if outcome in TERMINAL:
                    row.status, row.failure_code, row.completed_at = outcome, error, utc_now()
                elif index == 1:
                    row.status = "REQUIRES_RECONCILIATION"
            db.flush()
            result = Transaction.model_validate(row)
        if result.status in TERMINAL or index == 1:
            return result
        sleep(1)
    raise RuntimeError("Lượt xử lý kết thúc ngoài dự kiến.")


def history(db: Session, user_id: UUID | None, limit: int, offset: int) -> History:
    query = select(PaymentTransaction)
    if user_id is not None:
        query = query.where(PaymentTransaction.user_id == user_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    query = query.order_by(PaymentTransaction.created_at.desc(), PaymentTransaction.id).limit(limit).offset(offset)
    return History(items=[Transaction.model_validate(row) for row in db.scalars(query)],
                   total=total, limit=limit, offset=offset)
