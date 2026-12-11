"""Tạo khoản vay demo và lịch quá khứ trong Loan DB, qua identity User thật."""
import hashlib
import os
from datetime import timedelta
from decimal import Decimal
from uuid import UUID, uuid5

import httpx
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database import SessionLocal
from app.models import Loan, LoanProduct, utc_now
from app.schemas import ApplicationRequest
from app.services.loan_service import has_active_loan, make_application, product_rejection, store_approved_loan
from app.services.schedule import business_date, calculate_installment_schedule
from seed import STANDARD_PRODUCT_ID, seed_products


def customer_id() -> UUID:
    """Login qua User rồi đọc hồ sơ Customer. Loan không truy cập User DB."""
    base = os.getenv("USER_SERVICE_URL", "http://user-service:8000")
    with httpx.Client(base_url=base, timeout=5, trust_env=False) as http:
        login = http.post("/api/v1/auth/login", data={
            "username": os.environ["DEMO_CUSTOMER_EMAIL"], "password": os.environ["DEMO_CUSTOMER_PASSWORD"],
        })
        login.raise_for_status()
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        profile = http.get("/api/v1/users/me", headers=headers)
        profile.raise_for_status()
        return UUID(profile.json()["user_id"])


def seed_loan(user_id: UUID) -> bool:
    """Dùng ID đơn ổn định kể cả khi loan đã tất toán. Chỉ tính/ghi kỳ trong lượt đầu."""
    app_id = uuid5(user_id, "f168-demo-application-v1")
    lock = int.from_bytes(hashlib.sha256(app_id.bytes).digest()[:8], "big", signed=True)
    vnd, months, rate = 12_000_000, 12, Decimal("0.12")
    with SessionLocal.begin() as db:
        db.execute(select(func.pg_advisory_xact_lock(lock)))
        existing = db.scalar(select(Loan).where(Loan.application_id == app_id))
        if existing:
            if (existing.user_id, existing.product_id, existing.principal_amount, existing.term_months,
                existing.annual_interest_rate) != (user_id, STANDARD_PRODUCT_ID, vnd, months, rate):
                raise ValueError("Khoản vay demo hiện có không khớp seed.")
            return False
        if has_active_loan(db, user_id):
            raise ValueError("Customer này đã có khoản vay ACTIVE ngoài seed demo.")
        product = db.get(LoanProduct, STANDARD_PRODUCT_ID, with_for_update={"read": True})
        payload = ApplicationRequest(product_id=STANDARD_PRODUCT_ID, requested_amount=vnd, term_months=months)
        if product is None or product.annual_interest_rate != rate or product_rejection(product, payload):
            raise ValueError("Gói chuẩn đã đổi điều kiện. Dùng project demo sạch để tạo khoản vay mới.")
        now = utc_now()
        start = business_date(now) - timedelta(days=100)
        schedule = calculate_installment_schedule(vnd, months, rate, start)
        application = make_application(user_id, payload, rate)
        application.id = app_id
        store_approved_loan(db, application, start, schedule, now)
        return True


def main() -> None:
    if os.getenv("F168_DEMO_SEED") != "1":
        raise SystemExit("Chỉ chạy seed trong project demo/test riêng.")
    try:
        user_id = customer_id()
        with SessionLocal() as db:
            products = seed_products(db)
        loan = seed_loan(user_id)
        print(f"Demo products: created={products}; Demo loan: created={int(loan)}")
    except (httpx.HTTPError, KeyError, TypeError):
        raise SystemExit("Không xác thực được Customer demo qua User Service.") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except IntegrityError:
        raise SystemExit("Xung đột dữ liệu khi seed. Khoản vay và lịch mới đã được rollback.") from None
    except SQLAlchemyError:
        raise SystemExit("Lỗi lưu dữ liệu demo trong Loan DB.") from None


if __name__ == "__main__":
    main()
