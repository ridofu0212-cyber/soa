"""Fixture trước luật mới, dùng riêng cho Chromium Phase 5.1."""

import os
from decimal import Decimal
from uuid import UUID

import httpx

from app.database import SessionLocal
from app.models import LoanApplication, LoanProduct
from seed import STANDARD_PRODUCT_ID


def main():
    if os.getenv("F168_PHASE51_ISOLATED") != "1":
        raise SystemExit("Chỉ chạy trong DB test cô lập.")
    with httpx.Client(base_url=os.getenv("F168_GATEWAY_URL", "http://gateway:8080"), trust_env=False) as http:
        login = http.post("/api/v1/auth/login", data={
            "username": os.environ["DEMO_CUSTOMER_EMAIL"], "password": os.environ["DEMO_CUSTOMER_PASSWORD"],
        })
        login.raise_for_status()
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        profile = http.get("/api/v1/users/me", headers=headers)
        profile.raise_for_status()
        customer = UUID(profile.json()["user_id"])
    same_prefix = UUID(int=customer.int ^ 1)
    with SessionLocal.begin() as db:
        db.add(LoanApplication(user_id=same_prefix, product_id=STANDARD_PRODUCT_ID, requested_amount=7_654_321,
                               term_months=3, annual_interest_rate_snapshot=Decimal("0.12"),
                               status="REJECTED", rejection_code="ACTIVE_LOAN_LIMIT"))
        db.add(LoanProduct(name="Gói legacy kiểm UI", min_amount=5_000_000, max_amount=8_000_000,
                           annual_interest_rate=Decimal("0.12"), allowed_terms_months=[3, 5], is_active=True))
    print("Fixture browser legacy và prefix đã sẵn sàng.")


if __name__ == "__main__":
    main()
