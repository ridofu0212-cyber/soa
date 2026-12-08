from sqlalchemy import DATE, VARCHAR, Connection, create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from .config import database_url
from .models import Base

engine = create_engine(
    database_url(),
    pool_pre_ping=True,
    pool_timeout=3,
    connect_args={"connect_timeout": 3},
    hide_parameters=True,
)
SessionLocal = sessionmaker(bind=engine)

# Khóa nghiệp vụ riêng của User DB để các tiến trình startup dùng chung một thứ tự.
PROFILE_SCHEMA_LOCK = 168052
PROFILE_DDL = {
    "date_of_birth": "ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS date_of_birth DATE",
    "address": "ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS address VARCHAR(255)",
}


def missing_profile_columns(connection: Connection) -> list[str]:
    """Kiểm đúng kiểu, nullable và mặc định; báo xung đột trước khi động tới dữ liệu."""
    columns = {column["name"]: column for column in inspect(connection).get_columns("user_profiles")}
    missing = []
    for name in PROFILE_DDL:
        column = columns.get(name)
        if column is None:
            missing.append(name)
            continue

        data_type = column["type"]
        valid_type = isinstance(data_type, DATE) if name == "date_of_birth" else (
            isinstance(data_type, VARCHAR) and data_type.length == 255
        )
        if not valid_type or not column["nullable"] or column["default"] is not None:
            expected = "DATE" if name == "date_of_birth" else "VARCHAR(255)"
            raise RuntimeError(f"Schema User: user_profiles.{name} phải là {expected} nullable, không có DEFAULT.")
    return missing


def initialize_database() -> None:
    """Khởi tạo User DB và nâng schema cũ trước khi service nhận request."""
    with engine.begin() as connection:
        connection.execute(text("SELECT 1"))
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": PROFILE_SCHEMA_LOCK})
        Base.metadata.create_all(bind=connection)

        missing = missing_profile_columns(connection)
        for name in missing:
            connection.execute(text(PROFILE_DDL[name]))
        if missing and missing_profile_columns(connection):
            raise RuntimeError("Schema User: còn thiếu cột hồ sơ sau khi nâng cấp.")
