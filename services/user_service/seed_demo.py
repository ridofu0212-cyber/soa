"""Tạo hai tài khoản mẫu trong User DB của project demo/test riêng."""
import os
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models import User, UserProfile
from app.schemas import normalize_email
from app.security import password_hash
from seed import seed_admin


def seed_customer(email: str, password: str) -> bool:
    """Giữ profile/mật khẩu của tài khoản đã seed. Từ chối khi email bị trùng ngoài dự kiến."""
    with SessionLocal.begin() as db:
        statement = insert(User).values(id=uuid4(), email=email, password_hash=password_hash.hash(password),
                                        role="CUSTOMER", status="ACTIVE", email_verified=True)
        user_id = db.execute(statement.on_conflict_do_nothing(constraint="uq_users_email").returning(User.id)).scalar()
        if user_id:
            db.add(UserProfile(user_id=user_id, full_name="Khách hàng demo"))
            return True
        user = db.scalar(select(User).where(User.email == email))
        profile = db.scalar(select(UserProfile.id).where(UserProfile.user_id == user.id))
        if user.role != "CUSTOMER" or user.status != "ACTIVE" or not user.email_verified or not profile:
            raise ValueError("Email demo đã có tài khoản không tương thích.")
        if not password_hash.verify(password, user.password_hash):
            raise ValueError("Mật khẩu demo không khớp tài khoản hiện có.")
        return False


def main() -> None:
    if os.getenv("F168_DEMO_SEED") != "1":
        raise SystemExit("Chỉ chạy seed trong project demo/test riêng.")
    try:
        admin = normalize_email(os.environ["ADMIN_EMAIL"])
        customer = normalize_email(os.environ["DEMO_CUSTOMER_EMAIL"])
        admin_password = os.environ["ADMIN_PASSWORD"]
        customer_password = os.environ["DEMO_CUSTOMER_PASSWORD"]
        if admin == customer or min(len(admin_password), len(customer_password)) < 8:
            raise ValueError("Dùng hai email khác nhau và mật khẩu tối thiểu 8 ký tự.")
        with SessionLocal() as db:
            admin_created = seed_admin(db, admin, admin_password)
            account = db.scalar(select(User).where(User.email == admin))
            if not password_hash.verify(admin_password, account.password_hash):
                raise ValueError("Mật khẩu Admin không khớp tài khoản hiện có.")
        customer_created = seed_customer(customer, customer_password)
        print(f"Demo Admin: created={int(admin_created)}; Demo Customer: created={int(customer_created)}")
    except KeyError:
        raise SystemExit("Cần cấu hình ADMIN_* và DEMO_CUSTOMER_* trong .env.") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except SQLAlchemyError:
        raise SystemExit("Lỗi lưu tài khoản demo trong User DB.") from None


if __name__ == "__main__":
    main()
