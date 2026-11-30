import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

import idna
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, SecretStr, StringConstraints
from pydantic import field_validator

from .models import EMAIL_VERIFICATION


EMAIL_LOCAL_PART = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}")
EMAIL_DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
EMAIL_MAX_LENGTH = 254
OTP_PATTERN = r"^[0-9]{6}$"


def normalize_email(value: str) -> str:
    """Chuẩn hóa và kiểm tra cú pháp địa chỉ mailbox trước khi lưu hoặc tra."""
    if not isinstance(value, str):
        raise ValueError("Email phải là chuỗi.")
    email = value.strip().lower()
    if len(email) > EMAIL_MAX_LENGTH or email.count("@") != 1:
        raise ValueError("Email không hợp lệ.")
    local, domain = email.split("@")
    if not EMAIL_LOCAL_PART.fullmatch(local):
        raise ValueError("Email không hợp lệ.")
    if local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValueError("Email không hợp lệ.")

    # Domain Unicode được đổi sang IDNA ASCII để có cùng giá trị khi lưu và gửi SMTP.
    try:
        ascii_domain = idna.encode(domain, uts46=True, std3_rules=True).decode("ascii")
    except idna.IDNAError as exc:
        raise ValueError("Tên miền email không hợp lệ.") from exc
    labels = ascii_domain.split(".")
    if len(labels) < 2 or not all(EMAIL_DOMAIN_LABEL.fullmatch(label) for label in labels):
        raise ValueError("Tên miền email không hợp lệ.")
    if not any(character.isalpha() for character in labels[-1]):
        raise ValueError("Tên miền email không hợp lệ.")
    normalized = f"{local}@{ascii_domain}"
    if len(normalized) > EMAIL_MAX_LENGTH:
        raise ValueError("Email không hợp lệ.")
    return normalized


def reject_control_characters(value: str) -> str:
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError("Không chấp nhận ký tự điều khiển.")
    return value


Email = Annotated[
    str, Field(max_length=EMAIL_MAX_LENGTH, json_schema_extra={"format": "email"}),
    BeforeValidator(normalize_email),
]
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150),
    AfterValidator(reject_control_characters),
]
Phone = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20),
    AfterValidator(reject_control_characters),
]
Password = Annotated[SecretStr, StringConstraints(min_length=8)]
OtpPurpose = Literal[EMAIL_VERIFICATION]
AccountStatus = Literal["ACTIVE", "INACTIVE"]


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


class EmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class RegisterRequest(EmailRequest):
    password: Password
    full_name: FullName


class VerifyEmailRequest(EmailRequest):
    otp: Annotated[SecretStr, Field(json_schema_extra={"pattern": OTP_PATTERN})]
    purpose: OtpPurpose

    @field_validator("otp")
    @classmethod
    def validate_otp(cls, value: SecretStr) -> SecretStr:
        if not re.fullmatch(OTP_PATTERN, value.get_secret_value()):
            raise ValueError("OTP phải gồm 6 chữ số.")
        return value


class OtpSentResponse(BaseModel):
    user_id: UUID
    email: str
    purpose: OtpPurpose
    expires_at: datetime


class VerificationResponse(BaseModel):
    user_id: UUID
    status: AccountStatus
    email_verified: bool


class VerifiedEmailResponse(BaseModel):
    user_id: UUID
    email: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class ProfilePatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: FullName | None = None
    phone: Phone | None = None

    @field_validator("full_name", mode="before", json_schema_input_type=FullName)
    @classmethod
    def reject_null_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Họ tên không được null.")
        return value


class ProfileResponse(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    phone: str | None
    updated_at: datetime
