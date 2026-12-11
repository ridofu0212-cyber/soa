import hashlib
import secrets
from datetime import timedelta
from uuid import UUID, uuid4

from pwdlib import PasswordHash
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import PaymentOtp, utc_now
from ..schemas import Authorization, Challenge, VerifyRequest
from . import loan_client, mailer, user_client

password_hash = PasswordHash.recommended()


def request_otp(db: Session, user_id: UUID, installment_id: UUID, request_id: str) -> Challenge:
    """Lấy email/kỳ qua HTTP, rồi khóa theo user để cả lần gửi đầu cũng tính chung quota."""
    recipient = user_client.verified_email(user_id, request_id)
    loan_client.payable(user_id, installment_id, request_id)
    code = f"{secrets.randbelow(1_000_000):06d}"
    hashed = password_hash.hash(code)
    lock_id = int.from_bytes(hashlib.sha256(user_id.bytes).digest()[:8], "big", signed=True)
    with db.begin():
        db.execute(select(func.pg_advisory_xact_lock(lock_id)))
        now = utc_now()
        count, latest = db.execute(select(func.count(), func.max(PaymentOtp.created_at)).where(
            PaymentOtp.user_id == user_id, PaymentOtp.created_at > now - timedelta(minutes=15),
        )).one()
        if count >= 5 or (latest and latest > now - timedelta(seconds=60)):
            raise ApiError(429, "OTP_RATE_LIMITED", "Vui lòng đợi trước khi yêu cầu OTP mới.")
        old = select(PaymentOtp).where(PaymentOtp.user_id == user_id, PaymentOtp.installment_id == installment_id,
                                       (~PaymentOtp.consumed) | PaymentOtp.authorization_token.is_not(None))
        for item in db.scalars(old.order_by(PaymentOtp.id).with_for_update()):
            item.consumed = True
            item.authorization_token = item.authorization_expires_at = None
        challenge = Challenge(challenge_id=uuid4(), expires_at=now + timedelta(minutes=5))
        db.add(PaymentOtp(id=challenge.challenge_id, user_id=user_id, installment_id=installment_id,
                          otp_hash=hashed, expires_at=challenge.expires_at, created_at=now))

    try:
        mailer.send_payment_otp(recipient, code)
    except mailer.EmailDeliveryError as exc:
        # Commit trước SMTP. Chỉ thu hồi đúng challenge lỗi nếu chưa được verify.
        with db.begin():
            row = db.get(PaymentOtp, challenge.challenge_id, with_for_update=True)
            if row and not row.consumed:
                row.consumed = True
        raise ApiError(503, "EMAIL_DELIVERY_FAILED", "Chưa gửi được OTP thanh toán.") from exc
    return challenge


def verify(db: Session, user_id: UUID, payload: VerifyRequest) -> Authorization:
    """Khóa đúng challenge. Ghi lần sai trước khi trả lỗi; chỉ phát một vé khi đúng."""
    with db.begin():
        row = db.scalar(select(PaymentOtp).where(PaymentOtp.id == payload.challenge_id,
                        PaymentOtp.user_id == user_id, PaymentOtp.installment_id == payload.installment_id)
                        .with_for_update())
        now = utc_now()
        if not row:
            raise ApiError(404, "CHALLENGE_NOT_FOUND", "Không tìm thấy yêu cầu OTP.")
        if row.attempts >= 5:
            raise ApiError(400, "OTP_ATTEMPTS_EXCEEDED", "OTP đã hết số lần thử.")
        if row.consumed:
            raise ApiError(409, "OTP_ALREADY_USED", "OTP đã dùng hoặc bị thu hồi.")
        if row.expires_at <= now:
            raise ApiError(400, "OTP_EXPIRED", "OTP đã hết hạn.")
        if password_hash.verify(payload.otp, row.otp_hash):
            row.consumed = True
            row.authorization_token = uuid4()
            row.authorization_expires_at = now + timedelta(minutes=5)
            return Authorization(payment_authorization=row.authorization_token,
                                 authorization_expires_at=row.authorization_expires_at)
        row.attempts += 1
        if row.attempts == 5:
            row.consumed = True
    raise ApiError(400, "INVALID_OTP", "Mã OTP không đúng.")
