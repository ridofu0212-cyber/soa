"""Chỉ tạo Customer đã verified trong project nghiệm thu dùng một lần."""
import os
from uuid import uuid4

from app.database import SessionLocal
from app.models import User, UserProfile
from app.security import password_hash
from app.schemas import normalize_email


def main():
    if os.getenv("F168_PHASE4_ISOLATED") != "1":
        raise SystemExit("Cần project test riêng.")
    recipient = os.getenv("F168_SMOKE_EMAIL")
    emails = [recipient] if recipient else [f"f168-p4-{n}@example.com" for n in range(4)]
    stored = password_hash.hash(os.environ["ADMIN_PASSWORD"])
    with SessionLocal.begin() as db:
        for email in emails:
            user = User(id=uuid4(), email=normalize_email(email), role="CUSTOMER", status="ACTIVE",
                        email_verified=True, password_hash=stored)
            db.add(user)
            db.flush()
            db.add(UserProfile(user_id=user.id, full_name="Payment acceptance"))
    print("Customer fixture ready.")


if __name__ == "__main__":
    main()
