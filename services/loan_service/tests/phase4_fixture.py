"""Đọc/ghi fixture chỉ trong Loan DB của project test. Tạo khoản vay qua Gateway thật."""
import os
import sys
from uuid import UUID

import httpx
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Installment, Loan, SettlementOperation
from tests.test_live import API, application_payload, set_due_dates_for_isolated_loan


def main(mode):
    assert os.getenv("F168_PHASE4_ISOLATED") == "1"
    recipient = os.getenv("F168_SMOKE_EMAIL")
    emails = [recipient] if recipient else [f"f168-p4-{n}@example.com" for n in range(4)]
    with httpx.Client(base_url=os.getenv("F168_GATEWAY_URL", "http://gateway:8080"), trust_env=False, timeout=15) as http:
        for email in emails:
            login = http.post(API + "/auth/login", data={"username": email, "password": os.environ["F168_TEST_PASSWORD"]})
            assert login.status_code == 200
            headers = {"Authorization": "Bearer " + login.json()["access_token"]}
            if mode == "prepare":
                response = http.post(API + "/loan-applications", headers=headers, json=application_payload())
                assert response.status_code == 201 and response.json()["status"] == "APPROVED"
                assert len(set_due_dates_for_isolated_loan(response.json()["loan_id"])) == 3
                continue
            assert mode == "audit"
            history = http.get(API + "/payment-transactions", headers=headers).json()
            assert history["total"] == 1
            tx = history["items"][0]
            with SessionLocal() as db:
                loan = db.get(Loan, UUID(tx["loan_id"]))
                paid = db.get(Installment, UUID(tx["installment_id"]))
                operations = db.scalars(select(SettlementOperation).where(
                    SettlementOperation.installment_id == paid.id)).all()
                assert len(operations) == 1 and operations[0].operation_id == UUID(tx["operation_id"])
                snapshot = operations[0].result_snapshot
                assert snapshot["request"] == {"installment_id": str(paid.id), "user_id": tx["user_id"],
                                               "payment_transaction_id": tx["id"], "amount": tx["amount"]}
                assert paid.status == "PAID" and paid.paid_at and paid.principal_paid == paid.principal_due == 4_000_000
                assert paid.interest_paid == paid.interest_due == 120_000 and tx["amount"] == 4_120_000
                assert snapshot["result"]["outstanding_principal"] == loan.outstanding_principal == 8_000_000
                assert loan.status == "ACTIVE" and loan.principal_amount == 12_000_000
    print("Loan fixture " + mode + " OK")


if __name__ == "__main__":
    main(sys.argv[1])
