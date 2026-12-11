import os
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import SessionLocal, initialize_database
from app.models import User, UserProfile
from app.schemas import normalize_email
from app.security import password_hash


def seed_admin(db: Session, email: str, password: str) -> bool:
    """Tạo Admin và profile trong một commit. Email đã tồn tại không bị ghi đè."""
    email = normalize_email(email)
    if len(password) < 8:
        raise ValueError("ADMIN_PASSWORD cần ít nhất 8 ký tự.")

    new_admin = (
        insert(User)
        .values(id=uuid4(), email=email, password_hash=password_hash.hash(password),
                role="ADMIN", status="ACTIVE", email_verified=True)
        .on_conflict_do_nothing(constraint="uq_users_email")
        .returning(User.id)
    )
    user_id = db.execute(new_admin).scalar_one_or_none()
    if user_id is None:
        existing = db.execute(select(User).where(User.email == email)).scalar_one()
        profile_id = db.scalar(select(UserProfile.id).where(UserProfile.user_id == existing.id))
        is_ready_admin = existing.role == "ADMIN" and existing.status == "ACTIVE" and existing.email_verified
        db.rollback()
        if not is_ready_admin:
            raise ValueError("ADMIN_EMAIL đang được dùng bởi account không phải Admin ACTIVE đã verify.")
        if profile_id is None:
            raise ValueError("Admin đã có sẵn nhưng thiếu profile.")
        return False

    db.add(UserProfile(user_id=user_id, full_name="F168 Admin"))
    db.commit()
    return True


def main() -> None:
    try:
        email = os.environ["ADMIN_EMAIL"]
        password = os.environ["ADMIN_PASSWORD"]
    except KeyError:
        raise SystemExit("Cần cấu hình ADMIN_EMAIL và ADMIN_PASSWORD.") from None

    try:
        initialize_database()
        with SessionLocal() as db:
            created = seed_admin(db, email, password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except SQLAlchemyError:
        raise SystemExit("Không thể seed Admin. Kiểm tra kết nối và schema User DB.") from None

    if created:
        print("Đã tạo Admin và profile.")
    else:
        print("Admin đã tồn tại. Giữ nguyên dữ liệu hiện có.")


if __name__ == "__main__":
    main()
