from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import User, UserProfile
from ..schemas import OtpSentResponse, ProfilePatchRequest, ProfileResponse
from ..schemas import RegisterRequest, TokenResponse, normalize_email
from ..security import DUMMY_PASSWORD_HASH, create_access_token, invalid_credentials, password_hash
from . import otp_service


def register(db: Session, payload: RegisterRequest) -> OtpSentResponse:
    """Lưu user, profile và OTP trong một transaction rồi mới gọi SMTP."""
    user = User(
        email=payload.email,
        password_hash=password_hash.hash(payload.password.get_secret_value()),
        role="CUSTOMER",
        status="ACTIVE",
    )
    db.add(user)
    try:
        # Flush gửi INSERT tới PostgreSQL, lấy UUID và để unique constraint xử lý tranh chấp.
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "pgcode", None) == "23505" and exc.orig.diag.constraint_name == "uq_users_email":
            raise ApiError(409, "EMAIL_ALREADY_REGISTERED", "Email đã được đăng ký.") from None
        raise

    db.add(UserProfile(user_id=user.id, full_name=payload.full_name))
    locked_user = otp_service.get_user_for_otp(db, user.email)
    challenge, otp = otp_service.create_email_challenge(db, locked_user)
    return otp_service.commit_and_send_email(db, locked_user, challenge, otp)


def require_active_verified(user: User) -> None:
    """Quyền sử dụng tài khoản dựa trên trạng thái hiện tại trong User DB."""
    if user.status != "ACTIVE":
        raise ApiError(403, "ACCOUNT_INACTIVE", "Tài khoản không hoạt động.")
    if not user.email_verified:
        raise ApiError(403, "EMAIL_NOT_VERIFIED", "Email chưa được xác minh.")


def login(db: Session, username: str, password: str) -> TokenResponse:
    """Đọc email từ username của form, đối chiếu hash rồi mới xét trạng thái."""
    try:
        email = normalize_email(username)
    except ValueError as exc:
        raise invalid_credentials() from exc

    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    stored_hash = DUMMY_PASSWORD_HASH if user is None else user.password_hash
    password_matches = password_hash.verify(password, stored_hash)
    if user is None or not password_matches:
        raise invalid_credentials()

    require_active_verified(user)
    return TokenResponse(access_token=create_access_token(user.id, user.role))


def get_account(db: Session, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "USER_NOT_FOUND", "Không tìm thấy tài khoản.")
    return user


def get_profile(db: Session, user_id: UUID) -> UserProfile:
    """Tra đúng profile 1–1 từ ID của người gọi đã xác thực."""
    profile_query = select(UserProfile).where(UserProfile.user_id == user_id)
    profile = db.execute(profile_query).scalar_one_or_none()
    if profile is None:
        raise ApiError(404, "PROFILE_NOT_FOUND", "Không tìm thấy hồ sơ.")
    return profile


def profile_response(user: User, profile: UserProfile) -> ProfileResponse:
    return ProfileResponse(
        user_id=user.id, email=user.email, full_name=profile.full_name,
        phone=profile.phone, date_of_birth=profile.date_of_birth,
        address=profile.address, updated_at=profile.updated_at,
    )


def update_profile(db: Session, user: User, payload: ProfilePatchRequest) -> ProfileResponse:
    """Cập nhật trường có mặt trong PATCH; null xóa trường tùy chọn."""
    profile = get_profile(db, user.id)
    if "full_name" in payload.model_fields_set:
        profile.full_name = payload.full_name
    if "phone" in payload.model_fields_set:
        profile.phone = payload.phone
    if "date_of_birth" in payload.model_fields_set:
        profile.date_of_birth = payload.date_of_birth
    if "address" in payload.model_fields_set:
        profile.address = payload.address
    db.flush()
    result = profile_response(user, profile)
    db.commit()
    return result
