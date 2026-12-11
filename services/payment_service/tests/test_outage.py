"""Gọi Gateway khi đúng dependency trong project test đã thực sự dừng."""
import os
from uuid import uuid4

import pytest
from jose import jwt
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import PaymentOtp, utc_now
from tests.smoke import API, client, login


@pytest.mark.skipif(os.getenv("F168_DOWN") not in ("user", "loan"), reason="Chỉ chạy trong bước outage cô lập.")
def test_payment_dependency_down():
    dependency = os.environ["F168_DOWN"]
    with client() as http:
        if dependency == "loan":
            auth = login(http, "f168-p4-0@example.com")
        else:
            # Mô phỏng JWT đã được cấp ngay trước khi User dừng.
            now = int(utc_now().timestamp())
            token = jwt.encode({"sub": str(uuid4()), "role": "CUSTOMER", "iat": now, "exp": now + 3600},
                               os.environ["JWT_SECRET_KEY"], algorithm="HS256")
            auth = {"Authorization": "Bearer " + token}
        with SessionLocal() as db:
            count = select(func.count()).select_from(PaymentOtp)
            before = db.scalar(count)
            reply = http.post(API + "/payment-otp-requests", headers=auth, json={"installment_id": str(uuid4())})
            assert reply.status_code == 503 and reply.json()["error"]["code"] == dependency.upper() + "_SERVICE_UNAVAILABLE"
            assert db.scalar(count) == before
