import os

from sqlalchemy import URL

SERVICE_NAME = "loan"


def database_url() -> URL:
    """Tách từng biến môi trường để mật khẩu có ký tự đặc biệt vẫn hợp lệ."""
    return URL.create(
        drivername="postgresql+psycopg2",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.environ["DB_NAME"],
    )


def validate_loan_config() -> None:
    """Kiểm tra cấu hình phù hợp với partial unique index và xác thực nội bộ."""
    jwt_key = os.getenv("JWT_SECRET_KEY", "")
    internal_token = os.getenv("INTERNAL_TOKEN", "")
    if len(jwt_key.encode()) < 32 or len(internal_token.encode()) < 32:
        raise RuntimeError("JWT_SECRET_KEY và INTERNAL_TOKEN cần ít nhất 32 byte mỗi giá trị.")
    if jwt_key == internal_token or not internal_token.isascii():
        raise RuntimeError("Cần hai secret riêng và INTERNAL_TOKEN phải là ASCII.")
    if os.getenv("MAX_ACTIVE_LOANS", "1") != "1":
        raise RuntimeError("MAX_ACTIVE_LOANS phải bằng 1 trong v1.")
