import secrets
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import EMAIL_VERIFICATION, OtpCode, User, utc_now
from ..schemas import OtpSentResponse, VerificationResponse
from ..security import password_hash
from . import mailer

OTP_TTL = timedelta(minutes=5)
OTP_COOLDOWN = timedelta(seconds=60)
OTP_WINDOW = timedelta(minutes=15)
OTP_MAX_ATTEMPTS = 5
OTP_MAX_SENDS = 5


def get_user_for_otp(db: Session, email: str) -> User:
    """Giữ khóa hàng user tới cuối transaction, trước khi đọc hay khóa challenge."""
    query = select(User).where(User.email == email).with_for_update()
    user = db.execute(query).scalar_one_or_none()
    if user is None:
        raise ApiError(404, "USER_NOT_FOUND", "Không tìm thấy tài khoản.")
    return user


def require_pending_verification(user: User) -> None:
    if user.status != "ACTIVE":
        raise ApiError(403, "ACCOUNT_INACTIVE", "Tài khoản không hoạt động.")
    if user.email_verified:
        raise ApiError(409, "EMAIL_ALREADY_VERIFIED", "Email đã được xác minh.")


def create_email_challenge(db: Session, user: User) -> tuple[OtpCode, str]:
    """Caller đã khóa user. Đếm cả challenge gửi lỗi, rồi lưu hash của mã mới."""
    now = utc_now()
    matching_codes = (OtpCode.user_id == user.id, OtpCode.purpose == EMAIL_VERIFICATION)
    window_query = select(func.count(), func.max(OtpCode.created_at)).where(
        *matching_codes, OtpCode.created_at > now - OTP_WINDOW,
    )
    send_count, latest_sent_at = db.execute(window_query).one()
    if send_count >= OTP_MAX_SENDS:
        raise ApiError(429, "OTP_RATE_LIMIT", "Đã yêu cầu 5 mã trong vòng 15 phút.")
    if latest_sent_at is not None and now - latest_sent_at < OTP_COOLDOWN:
        raise ApiError(429, "OTP_RESEND_TOO_SOON", "Hãy đợi đủ 60 giây trước khi yêu cầu mã mới.")

    old_query = select(OtpCode).where(*matching_codes, OtpCode.consumed.is_(False)).with_for_update()
    for old_challenge in db.execute(old_query).scalars():
        old_challenge.consumed = True

    otp = f"{secrets.randbelow(1_000_000):06d}"
    challenge = OtpCode(
        user_id=user.id,
        purpose=EMAIL_VERIFICATION,
        otp_hash=password_hash.hash(otp),
        expires_at=now + OTP_TTL,
        created_at=now,
    )
    db.add(challenge)
    db.flush()
    return challenge, otp


def commit_and_send_email(db: Session, user: User, challenge: OtpCode, otp: str) -> OtpSentResponse:
    """Commit trước SMTP. Nếu lỗi, transaction mới chỉ đánh dấu challenge vừa gửi."""
    challenge_id = challenge.id
    result = OtpSentResponse(
        user_id=user.id, email=user.email, purpose=EMAIL_VERIFICATION, expires_at=challenge.expires_at,
    )
    db.commit()

    try:
        mailer.send_verification_otp(result.email, otp)
    except mailer.EmailDeliveryError:
        failed_query = select(OtpCode).where(OtpCode.id == challenge_id).with_for_update()
        failed_challenge = db.execute(failed_query).scalar_one()
        if not failed_challenge.consumed:
            failed_challenge.consumed = True
        db.commit()
        raise ApiError(503, "EMAIL_DELIVERY_FAILED", "Chưa gửi được email. Hãy thử gửi lại sau.") from None

    return result


def resend_verification(db: Session, email: str) -> OtpSentResponse:
    """Gửi lại cho email chưa verify, cùng thứ tự khóa user → challenge."""
    user = get_user_for_otp(db, email)
    require_pending_verification(user)
    challenge, otp = create_email_challenge(db, user)
    return commit_and_send_email(db, user, challenge, otp)


def verify_email(db: Session, email: str, otp: str, purpose: str) -> VerificationResponse:
    """Khóa user và challenge mới nhất. Commit lần sai hoặc xác minh thành công."""
    user = get_user_for_otp(db, email)
    require_pending_verification(user)
    query = (
        select(OtpCode)
        .where(OtpCode.user_id == user.id, OtpCode.purpose == purpose)
        .order_by(OtpCode.created_at.desc(), OtpCode.id.desc())
        .limit(1)
        .with_for_update()
    )
    challenge = db.execute(query).scalar_one_or_none()
    if challenge is None:
        raise ApiError(404, "OTP_NOT_FOUND", "Chưa có mã xác minh.")
    if challenge.consumed:
        raise ApiError(409, "OTP_ALREADY_USED", "Mã xác minh đã được dùng hoặc vô hiệu.")
    if challenge.expires_at <= utc_now():
        raise ApiError(400, "OTP_EXPIRED", "Mã xác minh đã hết hạn.")
    if challenge.attempts >= OTP_MAX_ATTEMPTS:
        raise ApiError(400, "OTP_ATTEMPTS_EXCEEDED", "Đã dùng hết số lần nhập mã.")
    if not password_hash.verify(otp, challenge.otp_hash):
        challenge.attempts += 1
        # HTTP error sau commit, nên đóng session cũng không làm mất lần nhập sai.
        db.commit()
        raise ApiError(400, "INVALID_OTP", "Mã xác minh không đúng.")

    challenge.consumed = True
    user.email_verified = True
    response = VerificationResponse(user_id=user.id, status=user.status, email_verified=True)
    db.commit()
    return response
