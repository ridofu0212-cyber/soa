"""Nghiệm thu HTTP qua Uvicorn/Nginx thật và xác nhận trạng thái PostgreSQL riêng."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

import httpx
import pytest
from jose import jwt
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Installment, Loan, LoanApplication, SettlementOperation, utc_now
from app.services.schedule import business_date, calculate_installment_schedule
from seed import STANDARD_PRODUCT_ID, ZERO_INTEREST_PRODUCT_ID

pytestmark = pytest.mark.skipif(os.getenv("F168_PHASE3_LIVE") != "1", reason="Chạy qua script nghiệm thu Phase 3.")
API = "/api/v1"


@pytest.fixture
def gateway():
    with httpx.Client(base_url=os.getenv("F168_GATEWAY_URL", "http://gateway:8080"), timeout=15, trust_env=False) as client:
        yield client


@pytest.fixture
def internal():
    with httpx.Client(base_url=os.getenv("F168_LOAN_URL", "http://loan-service:8000"), timeout=15, trust_env=False) as client:
        yield client


def login(client, label):
    if label == "admin":
        email = "f168-p3-admin@example.com"
    else:
        email = f"f168-p3-{label}@example.com"
    response = client.post(API + "/auth/login", data={
        "username": email, "password": os.environ["F168_TEST_PASSWORD"],
    })
    assert response.status_code == 200, f"fixture login {label}: HTTP {response.status_code}"
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def signed_fixture(user_number):
    # Dùng claim ký hợp lệ để mô phỏng token cấp trước khi tài khoản đổi trạng thái.
    user_id = UUID(int=0xf1680000000040008000000000000000 + user_number)
    now = int(utc_now().timestamp())
    value = jwt.encode({"sub": str(user_id), "role": "CUSTOMER", "iat": now, "exp": now + 3600},
                       os.environ["JWT_SECRET_KEY"], algorithm="HS256")
    return {"Authorization": "Bearer " + value}


def expect_error(response, expected_status, expected_code):
    assert response.status_code == expected_status, f"expected {expected_status}, received {response.status_code}"
    error = response.json()["error"]
    assert error["code"] == expected_code
    assert error["request_id"] == response.headers["X-Request-ID"]


def application_payload(amount=12_000_000, term=3, product=STANDARD_PRODUCT_ID):
    return {"product_id": str(product), "requested_amount": amount, "term_months": term}


def current_counts():
    with SessionLocal() as db:
        return tuple(db.scalar(select(func.count()).select_from(table))
                     for table in (LoanApplication, Loan, Installment, SettlementOperation))


def test_seed_and_public_preview_have_no_writes(gateway):
    response = gateway.get(API + "/loan-products")
    assert response.status_code == 200
    page = response.json()
    products = {row["id"]: row for row in page["items"]}
    assert page["total"] == 2 and (page["limit"], page["offset"]) == (20, 0)
    standard = products[str(STANDARD_PRODUCT_ID)]
    zero = products[str(ZERO_INTEREST_PRODUCT_ID)]
    assert standard["name"] == "Vay Tiêu Dùng Nhanh" and Decimal(standard["annual_interest_rate"]) == Decimal("0.12")
    assert (standard["min_amount"], standard["max_amount"], standard["allowed_terms_months"]) == (5_000_000, 30_000_000, [3, 6, 12])
    assert zero["name"] == "Hỗ Trợ Lãi Suất 0%" and Decimal(zero["annual_interest_rate"]) == 0
    assert (zero["min_amount"], zero["max_amount"], zero["allowed_terms_months"]) == (2_000_000, 10_000_000, [3, 6])
    detail = gateway.get(f"{API}/loan-products/{STANDARD_PRODUCT_ID}")
    assert detail.status_code == 200 and detail.json() == standard

    counts = current_counts()
    response = gateway.post(f"{API}/loan-products/{STANDARD_PRODUCT_ID}/preview",
                            json={"requested_amount": 12_000_000, "term_months": 12})
    assert response.status_code == 200
    result = response.json()
    assert (result["total_interest"], result["total_payable"]) == (780_000, 12_780_000)
    assert len(result["schedule"]) == 12 and result["schedule"][0]["total_due"] == 1_120_000
    zero_preview = gateway.post(f"{API}/loan-products/{ZERO_INTEREST_PRODUCT_ID}/preview",
                                json={"requested_amount": 6_000_000, "term_months": 6})
    assert zero_preview.status_code == 200 and zero_preview.json()["total_interest"] == 0
    assert current_counts() == counts


def test_gateway_rejection_and_real_user_current_state(gateway):
    applicant = login(gateway, "a")
    path = API + "/loan-applications"
    before = current_counts()
    expect_error(gateway.post(path, json=application_payload()), 401, "INVALID_TOKEN")
    expect_error(gateway.post(path, json=application_payload(-1), headers=applicant), 422, "VALIDATION_ERROR")
    expect_error(gateway.post(path, json=application_payload("12000000"), headers=applicant), 422, "VALIDATION_ERROR")
    expect_error(gateway.post(path, json=application_payload(product=uuid4()), headers=applicant), 404, "PRODUCT_NOT_FOUND")
    expect_error(gateway.post(path, json=application_payload(), headers=signed_fixture(4)), 403, "EMAIL_NOT_VERIFIED")
    expect_error(gateway.post(path, json=application_payload(), headers=signed_fixture(5)), 403, "ACCOUNT_INACTIVE")
    expect_error(gateway.post(path, json=application_payload(), headers=signed_fixture(999)), 403, "ACCOUNT_NOT_ELIGIBLE")
    assert current_counts() == before
    rejections = [(application_payload(1), "AMOUNT_OUT_OF_RANGE"), (application_payload(term=7), "TERM_NOT_ALLOWED")]
    for payload, code in rejections:
        response = gateway.post(path, json=payload, headers=applicant)
        assert response.status_code == 201 and response.json()["status"] == "REJECTED"
        assert response.json()["rejection_code"] == code and response.json()["loan_id"] is None
    after = current_counts()
    assert after == (before[0] + 2, *before[1:])


@pytest.fixture(scope="module")
def accepted_loan():
    url = os.getenv("F168_GATEWAY_URL", "http://gateway:8080")
    with httpx.Client(base_url=url, timeout=15, trust_env=False) as gateway:
        headers = login(gateway, "a")
        trace_id = os.getenv("F168_TRACE_ID", str(uuid4()))
        headers["X-Request-ID"] = trace_id
        response = gateway.post(API + "/loan-applications", json=application_payload(), headers=headers)
        assert response.status_code == 201 and response.headers["X-Request-ID"] == trace_id
        approved = response.json()
        assert approved["status"] == "APPROVED" and len(approved["schedule"]) == 3
        assert approved["schedule"][0]["interest_due"] == 120_000
        return approved


def test_approval_queries_ownership_admin_and_snapshot(gateway, accepted_loan):
    approved = accepted_loan
    loan_id = approved["loan_id"]
    app_id = approved["id"]
    owner, other, admin = [login(gateway, label) for label in ("a", "b", "admin")]
    owned = gateway.get(API + "/loans", headers=owner)
    assert owned.status_code == 200 and owned.json()["total"] == 1
    assert owned.json()["items"][0]["id"] == loan_id
    assert gateway.get(API + "/loans", headers=other).json()["total"] == 0
    app_page = gateway.get(API + "/loan-applications", params={"limit": 1, "offset": 1}, headers=owner)
    assert app_page.status_code == 200 and app_page.json()["limit"] == app_page.json()["offset"] == 1
    assert app_page.json()["total"] >= 1

    for path, code in ((f"/loans/{loan_id}", "LOAN_NOT_FOUND"), (f"/loan-applications/{app_id}", "APPLICATION_NOT_FOUND"),
                       (f"/loans/{loan_id}/installments", "LOAN_NOT_FOUND")):
        assert gateway.get(API + path, headers=owner).status_code == 200
        assert gateway.get(API + path, headers=admin).status_code == 200
        expect_error(gateway.get(API + path, headers=other), 404, code)
    schedule = gateway.get(f"{API}/loans/{loan_id}/installments", headers=owner).json()
    installment_id = schedule["items"][0]["id"]
    assert schedule["total"] == 3 and schedule["items"][0]["status"] == "UNPAID"
    assert gateway.get(f"{API}/installments/{installment_id}", headers=owner).status_code == 200
    expect_error(gateway.get(f"{API}/installments/{installment_id}", headers=other), 404, "INSTALLMENT_NOT_FOUND")
    expect_error(gateway.get(API + "/admin/loans", headers=owner), 403, "ADMIN_REQUIRED")
    assert gateway.get(API + "/admin/loan-applications", headers=admin).status_code == 200
    assert gateway.get(API + "/admin/loans", headers=admin).status_code == 200
    expect_error(gateway.post(API + "/loan-applications", json=application_payload(), headers=admin),
               403, "CUSTOMER_REQUIRED")

    product_path = f"{API}/admin/loan-products/{STANDARD_PRODUCT_ID}"
    changed = gateway.patch(product_path, json={"annual_interest_rate": "0.24"}, headers=admin)
    assert changed.status_code == 200
    try:
        current = gateway.get(f"{API}/loan-applications/{app_id}", headers=owner).json()
        assert current["schedule"] == approved["schedule"]
        assert Decimal(current["annual_interest_rate_snapshot"]) == Decimal("0.12")
        assert Decimal(gateway.get(f"{API}/loans/{loan_id}", headers=owner).json()["annual_interest_rate"]) == Decimal("0.12")
    finally:
        assert gateway.patch(product_path, json={"annual_interest_rate": "0.12"}, headers=admin).status_code == 200


def test_admin_product_validation_and_inactive_application(gateway):
    admin = login(gateway, "admin")
    owner = login(gateway, "b")
    path = API + "/admin/loan-products"
    body = {"name": "Phase 3 fixture product", "min_amount": 100_000, "max_amount": 200_000,
            "annual_interest_rate": "0.04", "allowed_terms_months": [3], "is_active": False}
    for key, value in (("max_amount", 99), ("allowed_terms_months", [0]), ("annual_interest_rate", "-0.1"),
                       ("annual_interest_rate", 0.1), ("name", " "), ("is_active", "false")):
        invalid = gateway.post(path, json={**body, key: value}, headers=admin)
        assert invalid.status_code == 422
    created = gateway.post(path, json=body, headers=admin)
    assert created.status_code == 201
    product_id = created.json()["id"]
    assert gateway.get(path, headers=admin).json()["total"] > gateway.get(API + "/loan-products").json()["total"]
    expect_error(gateway.get(f"{API}/loan-products/{product_id}"), 404, "PRODUCT_NOT_FOUND")
    result = gateway.post(API + "/loan-applications", json=application_payload(150_000, 3, product_id), headers=owner)
    assert result.status_code == 201 and result.json()["rejection_code"] == "PRODUCT_INACTIVE"
    expect_error(gateway.patch(f"{path}/{product_id}", json={"min_amount": 900_000}, headers=admin),
               422, "INVALID_PRODUCT_LIMITS")
    expect_error(gateway.patch(f"{path}/{product_id}", json={"max_amount": None}, headers=admin),
               422, "VALIDATION_ERROR")
    assert gateway.patch(f"{path}/{product_id}", json={"is_active": True}, headers=admin).status_code == 200
    assert gateway.get(f"{API}/loan-products/{product_id}").status_code == 200


def run_parallel(client, calls):
    begin = Barrier(2)

    def send(path, headers, payload):
        begin.wait(timeout=10)
        return client.post(path, headers=headers, json=payload)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(send, *call) for call in calls]
        return [future.result(timeout=18) for future in futures]


def test_c3_two_real_requests_approve_only_one(gateway):
    headers = login(gateway, "race")
    call = (API + "/loan-applications", headers, application_payload())
    responses = run_parallel(gateway, [call, call])
    assert all(reply.status_code == 201 for reply in responses)
    results = [reply.json() for reply in responses]
    assert sorted(result["status"] for result in results) == ["APPROVED", "REJECTED"]
    rejected = next(result for result in results if result["status"] == "REJECTED")
    assert rejected["rejection_code"] == "ACTIVE_LOAN_LIMIT"
    user_id = UUID(rejected["user_id"])
    with SessionLocal() as db:
        only_loan = db.scalars(select(Loan).where(Loan.user_id == user_id)).one()
        assert only_loan.status == "ACTIVE"
        assert db.scalar(select(func.count()).select_from(Installment).where(Installment.loan_id == only_loan.id)) == 3
        assert db.scalar(select(func.count()).select_from(LoanApplication).where(LoanApplication.user_id == user_id)) == 2


def internal_headers():
    return {"X-Internal-Token": os.environ["INTERNAL_TOKEN"]}


def operation(user_id, amount):
    return {"user_id": user_id, "amount": amount, "operation_id": str(uuid4()),
            "payment_transaction_id": str(uuid4())}


def set_due_dates_for_isolated_loan(loan_id):
    """Dựng lại lịch nhất quán từ ngày quá khứ trong DB test, không sửa ngày qua API."""
    with SessionLocal.begin() as db:
        loan = db.get(Loan, UUID(loan_id))
        assert loan.outstanding_principal == loan.principal_amount
        loan.loan_start_date = business_date() - timedelta(days=125)
        schedule = calculate_installment_schedule(
            loan.principal_amount, loan.term_months, loan.annual_interest_rate, loan.loan_start_date,
        )
        rows = db.scalars(select(Installment).where(Installment.loan_id == loan.id)
                          .order_by(Installment.installment_number)).all()
        for row, planned in zip(rows, schedule, strict=True):
            row.due_date = planned.due_date
        return [(f"{API}/internal/installments/{row.id}", row.total_due, row.principal_due) for row in rows]


def test_internal_validate_then_c1_c2_and_replay_snapshot(gateway, internal, accepted_loan):
    loan_id, user_id = accepted_loan["loan_id"], accepted_loan["user_id"]
    with SessionLocal() as db:
        first = db.scalar(select(Installment).where(Installment.loan_id == UUID(loan_id),
                                                     Installment.installment_number == 1))
        future_path = f"{API}/internal/installments/{first.id}"
        amount = first.total_due
    headers = internal_headers()
    expect_error(gateway.get(future_path, headers=headers), 403, "INTERNAL_ROUTE_FORBIDDEN")
    expect_error(internal.get(future_path), 403, "INVALID_INTERNAL_TOKEN")
    expect_error(internal.get(future_path, headers={"X-Internal-Token": "wrong"}), 403, "INVALID_INTERNAL_TOKEN")
    future = internal.get(future_path, headers=headers)
    assert future.status_code == 200 and future.json()["is_payable"] is False
    expect_error(internal.post(future_path + "/settlements", headers=headers, json=operation(user_id, amount)),
               400, "INSTALLMENT_NOT_DUE")

    fixtures = set_due_dates_for_isolated_loan(loan_id)
    first_path, first_amount, first_principal = fixtures[0]
    first_settle = first_path + "/settlements"
    valid = internal.get(first_path, headers=headers)
    assert valid.status_code == 200 and valid.json()["is_payable"]
    assert valid.json()["user_id"] == user_id and valid.json()["status"] == "OVERDUE"
    expect_error(internal.post(first_settle, headers=headers, json=operation(str(uuid4()), first_amount)),
               404, "INSTALLMENT_NOT_FOUND")
    expect_error(internal.post(first_settle, headers=headers, json=operation(user_id, first_amount - 1)),
               400, "SETTLEMENT_AMOUNT_MISMATCH")

    # C1 dùng hai operation ID và hai payment_transaction_id độc lập, cùng một kỳ.
    ops = [operation(user_id, first_amount), operation(user_id, first_amount)]
    replies = run_parallel(internal, [(first_settle, headers, op) for op in ops])
    assert sorted(reply.status_code for reply in replies) == [201, 409]
    winner_index = next(index for index, reply in enumerate(replies) if reply.status_code == 201)
    first_result = replies[winner_index].json()
    expect_error(replies[1 - winner_index], 409, "INSTALLMENT_ALREADY_PAID")
    assert first_result["outstanding_principal"] == 12_000_000 - first_principal
    assert first_result["interest_paid"] == first_amount - first_principal

    with SessionLocal() as db:
        first_installment = db.get(Installment, UUID(first_path.rsplit("/", 1)[-1]))
        assert first_installment.status == "PAID" and first_installment.paid_at is not None
        assert first_installment.principal_paid == first_principal
        assert db.scalar(select(func.count()).select_from(SettlementOperation).where(
            SettlementOperation.installment_id == first_installment.id,
        )) == 1
        assert db.get(Loan, UUID(loan_id)).outstanding_principal == 8_000_000

    # C2 dùng hai kỳ còn lại cùng loan, gửi ngược số thứ tự kỳ.
    second_calls = [(path + "/settlements", headers, operation(user_id, amount))
                    for path, amount, _ in reversed(fixtures[1:])]
    results = run_parallel(internal, second_calls)
    assert [result.status_code for result in results] == [201, 201]
    assert sorted(result.json()["outstanding_principal"] for result in results) == [0, 4_000_000]

    with SessionLocal() as db:
        loan = db.get(Loan, UUID(loan_id))
        assert loan.outstanding_principal == 0 and loan.status == "CLOSED"
        periods = db.scalars(select(Installment).where(Installment.loan_id == loan.id)).all()
        assert all(period.status == "PAID" for period in periods)
        assert sum(period.principal_paid for period in periods) == 12_000_000
        assert db.scalar(select(func.count()).select_from(SettlementOperation).where(
            SettlementOperation.installment_id.in_([period.id for period in periods]),
        )) == 3
        saved = db.scalar(select(SettlementOperation).where(
            SettlementOperation.operation_id == UUID(ops[winner_index]["operation_id"]),
        ))
        assert saved.result_snapshot["result"] == first_result

    same = internal.post(first_settle, headers=headers, json=ops[winner_index])
    assert same.status_code == 200 and same.json() == first_result
    for replacement in ({"amount": first_amount + 1}, {"user_id": str(uuid4())},
                        {"payment_transaction_id": str(uuid4())}):
        conflict = internal.post(first_settle, headers=headers, json={**ops[winner_index], **replacement})
        expect_error(conflict, 409, "OPERATION_ID_CONFLICT")
    expect_error(internal.post(fixtures[1][0] + "/settlements", headers=headers, json=ops[winner_index]),
               409, "OPERATION_ID_CONFLICT")


def test_same_operation_concurrent_replay(gateway, internal):
    owner = login(gateway, "b")
    created = gateway.post(API + "/loan-applications", headers=owner, json=application_payload())
    assert created.status_code == 201 and created.json()["status"] == "APPROVED"
    data = created.json()
    path, amount, principal = set_due_dates_for_isolated_loan(data["loan_id"])[0]
    payload = operation(data["user_id"], amount)
    call = (path + "/settlements", internal_headers(), payload)
    replies = run_parallel(internal, [call, call])
    assert sorted(reply.status_code for reply in replies) == [200, 201]
    assert replies[0].json() == replies[1].json()
    with SessionLocal() as db:
        loan = db.get(Loan, UUID(data["loan_id"]))
        assert loan.outstanding_principal == 12_000_000 - principal
        assert db.scalar(select(func.count()).select_from(SettlementOperation).where(
            SettlementOperation.operation_id == UUID(payload["operation_id"]),
        )) == 1
