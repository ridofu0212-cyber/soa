"""Các bước HTTP chung cho Gmail thật và bộ test SMTP mô phỏng. Không in token/OTP."""
import json
import os
import sys
from pathlib import Path
from tempfile import gettempdir
from uuid import UUID, uuid4

import httpx

from app.database import SessionLocal
from app.models import PaymentAttempt, PaymentOtp, PaymentTransaction
from sqlalchemy import select

API = "/api/v1"


def client():
    return httpx.Client(base_url=os.getenv("F168_GATEWAY_URL", "http://gateway:8080"), timeout=30, trust_env=False)


def login(http, email):
    r = http.post(API + "/auth/login", data={"username": email, "password": os.environ["F168_TEST_PASSWORD"]})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def request_code(http, auth, trace):
    loan = http.get(API + "/loans", headers=auth).json()["items"][0]
    assert loan["outstanding_principal"] == 12_000_000
    rows = http.get(API + f"/loans/{loan['id']}/installments", headers=auth).json()["items"]
    assert len([row for row in rows if row["is_payable"]]) >= 2
    first = min(rows, key=lambda row: row["installment_number"])
    r = http.post(API + "/payment-otp-requests", headers={**auth, "X-Request-ID": trace},
                  json={"installment_id": first["id"]})
    if (os.getenv("F168_SMOKE_EMAIL") and r.status_code == 503
            and r.json()["error"]["code"] == "EMAIL_DELIVERY_FAILED"):
        raise SystemExit(2)
    assert r.status_code == 201 and r.headers["X-Request-ID"] == trace
    assert set(r.json()) == {"challenge_id", "expires_at"}
    return {"challenge_id": r.json()["challenge_id"], "installment_id": first["id"]}


def verify(http, auth, challenge, code):
    r = http.post(API + "/payment-otp-verifications", headers=auth, json={**challenge, "otp": code})
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    return {"installment_id": challenge["installment_id"], "payment_authorization": r.json()["payment_authorization"]}


def audit(http, auth, tx, min_attempts=1):
    page = http.get(API + "/payment-transactions", headers=auth).json()
    assert page == {"items": [tx], "total": 1, "limit": 20, "offset": 0}
    assert tx["status"] == "SUCCESS" and tx["amount"] == 4_120_000
    for secret in ("payment_authorization", "authorization_token", "request_fingerprint", "idempotency_key", "otp_hash"):
        assert secret not in tx
    assert http.get(API + "/payment-transactions/" + tx["id"], headers=auth).json() == tx
    loan = http.get(API + "/loans/" + tx["loan_id"], headers=auth).json()
    item = http.get(API + "/installments/" + tx["installment_id"], headers=auth).json()
    assert item["status"] == "PAID" and item["principal_paid"] == 4_000_000 and item["interest_paid"] == 120_000
    assert loan["outstanding_principal"] == 8_000_000
    with SessionLocal() as db:
        rows = db.scalars(select(PaymentTransaction).where(PaymentTransaction.user_id == UUID(tx["user_id"]))).all()
        assert len(rows) == 1 and rows[0].id == UUID(tx["id"])
        otp = db.scalars(select(PaymentOtp).where(PaymentOtp.user_id == rows[0].user_id)).one()
        assert otp.consumed and otp.authorization_token is None and otp.authorization_expires_at is None
        attempts = db.scalars(select(PaymentAttempt).where(PaymentAttempt.transaction_id == rows[0].id)
                              .order_by(PaymentAttempt.attempt_number)).all()
        assert min_attempts <= len(attempts) and [a.attempt_number for a in attempts] == list(range(1, len(attempts)+1))
        assert any(a.outcome == "SUCCESS" for a in attempts)
        return [a.outcome for a in attempts]


def main(mode):
    assert os.environ["F168_PHASE4_ISOLATED"] == "1"
    state = Path(gettempdir()) / "f168-gmail-challenge.json"
    with client() as http:
        auth = login(http, os.environ["F168_SMOKE_EMAIL"])
        if mode == "send":
            data = request_code(http, auth, str(uuid4()))
            state.write_text(json.dumps(data))
        elif mode == "verify":
            payload = verify(http, auth, json.loads(state.read_text()), sys.stdin.readline().strip())
            state.unlink()
            headers = {**auth, "Idempotency-Key": str(uuid4())}
            r = http.post(API + "/payment-transactions", headers=headers, json=payload)
            assert r.status_code == 201
            replay = http.post(API + "/payment-transactions", headers=headers, json=payload)
            assert replay.status_code == 200 and replay.json() == r.json()
            assert audit(http, auth, r.json()) == ["SUCCESS"]
        else:
            raise ValueError("Chế độ không hợp lệ.")
    print("Payment smoke step OK")


if __name__ == "__main__":
    main(sys.argv[1])
