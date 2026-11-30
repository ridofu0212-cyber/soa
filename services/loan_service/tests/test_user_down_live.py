"""Chạy sau khi dừng đúng User Service trong project nghiệm thu."""
import os
from uuid import UUID

import httpx
import pytest
from jose import jwt
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import LoanApplication, utc_now
from seed import STANDARD_PRODUCT_ID


@pytest.mark.skipif(os.getenv("F168_EXPECT_USER_DOWN") != "1", reason="Chạy khi User Service test đã dừng.")
def test_user_down_returns_503_without_writing_application():
    customer_id = UUID("f1680000-0000-4000-8000-000000000001")
    now = int(utc_now().timestamp())
    token = jwt.encode({"sub": str(customer_id), "role": "CUSTOMER", "iat": now, "exp": now + 3600},
                       os.environ["JWT_SECRET_KEY"], algorithm="HS256")
    query = select(func.count()).select_from(LoanApplication).where(LoanApplication.user_id == customer_id)
    with SessionLocal() as db:
        before = db.scalar(query)

    url = os.getenv("F168_GATEWAY_URL", "http://gateway:8080")
    with httpx.Client(base_url=url, timeout=10, trust_env=False) as client:
        response = client.post("/api/v1/loan-applications", headers={"Authorization": "Bearer " + token},
                               json={"product_id": str(STANDARD_PRODUCT_ID), "requested_amount": 12_000_000, "term_months": 3})
    assert response.status_code == 503 and response.json()["error"]["code"] == "USER_SERVICE_UNAVAILABLE"
    with SessionLocal() as db:
        assert db.scalar(query) == before
