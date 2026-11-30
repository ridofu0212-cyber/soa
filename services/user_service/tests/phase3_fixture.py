"""Dữ liệu cho project nghiệm thu riêng, chạy trong User container và không mở API."""
import os
from uuid import UUID

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User, UserProfile
from app.security import password_hash
from seed import seed_admin


def main() -> None:
    if os.getenv("F168_PHASE3_ISOLATED") != "1":
        raise SystemExit("Chỉ chạy fixture trong project test Phase 3 riêng.")

    password = os.environ["ADMIN_PASSWORD"]
    with SessionLocal() as db:
        seed_admin(db, os.environ["ADMIN_EMAIL"], password)

    accounts = [
        ("a", "ACTIVE", True),
        ("b", "ACTIVE", True),
        ("race", "ACTIVE", True),
        ("pending", "ACTIVE", False),
        ("inactive", "INACTIVE", True),
    ]
    stored_hash = password_hash.hash(password)
    with SessionLocal.begin() as db:
        for number, (label, status, verified) in enumerate(accounts, start=1):
            user_id = UUID(int=0xf1680000000040008000000000000000 + number)
            email = f"f168-p3-{label}@example.com"
            current = db.scalar(select(User).where(User.email == email))
            if current is not None:
                if (current.id, current.role, current.status, current.email_verified) != (
                    user_id, "CUSTOMER", status, verified,
                ):
                    raise SystemExit("Fixture account đã đổi, cần dùng project test sạch.")
                continue
            db.add(User(id=user_id, email=email, password_hash=stored_hash,
                        role="CUSTOMER", status=status, email_verified=verified))
            db.flush()
            db.add(UserProfile(user_id=user_id, full_name=f"F168 Test {label}"))
    print("Phase 3 fixtures ready.")


if __name__ == "__main__":
    main()
