from fastapi import APIRouter, Depends, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from ..dependencies import get_db
from ..schemas import EmailRequest, ErrorResponse, OtpSentResponse, RegisterRequest
from ..schemas import TokenResponse, VerificationResponse, VerifyEmailRequest
from ..services import auth_service, otp_service

router = APIRouter(
    prefix="/api/v1/auth", tags=["Auth"],
    responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)


@router.post(
    "/register", status_code=201, response_model=OtpSentResponse,
    responses={409: {"model": ErrorResponse, "description": "Email đã tồn tại"}},
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> OtpSentResponse:
    """Tạo tài khoản Customer và gửi OTP xác minh qua email."""
    return auth_service.register(db, payload)


@router.post(
    "/verify-email", response_model=VerificationResponse,
    responses={code: {"model": ErrorResponse} for code in (400, 403, 404, 409)},
)
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)) -> VerificationResponse:
    """Dùng mã OTP gần nhất với purpose EMAIL_VERIFICATION."""
    return otp_service.verify_email(db, payload.email, payload.otp.get_secret_value(), payload.purpose)


@router.post(
    "/resend-verification", status_code=201, response_model=OtpSentResponse,
    responses={code: {"model": ErrorResponse} for code in (403, 404, 409, 429)},
)
def resend_verification(payload: EmailRequest, db: Session = Depends(get_db)) -> OtpSentResponse:
    """Tạo OTP mới, giới hạn 60 giây mỗi lần và tối đa 5 lần trong 15 phút."""
    return otp_service.resend_verification(db, payload.email)


@router.post(
    "/login", response_model=TokenResponse,
    responses={code: {"model": ErrorResponse} for code in (401, 403)},
)
def login(
    response: Response,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Nhận form URL-encoded với username là email, trả access token 60 phút."""
    result = auth_service.login(db, form.username, form.password)
    response.headers["Cache-Control"] = "no-store"
    return result
