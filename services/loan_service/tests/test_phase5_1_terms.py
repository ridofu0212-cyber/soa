"""BR-01 qua Gateway thật và PostgreSQL. Fixture legacy chỉ ghi vào DB test cô lập."""

import os
from datetime import timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Installment, LoanApplication, LoanProduct, utc_now
from app.schemas import ApplicationRequest
from app.services.loan_service import make_application, store_approved_loan
from app.services.schedule import business_date, calculate_installment_schedule
from tests.test_live import API, application_payload, current_counts, expect_error, internal, login, internal_headers
from seed import ZERO_INTEREST_PRODUCT_ID

pytestmark = pytest.mark.skipif(os.getenv("F168_PHASE51_ISOLATED") != "1", reason="Cần project test riêng.")
ADMIN_PRODUCTS = API + "/admin/loan-products"
PRODUCT = {"name": "BR-01 test", "min_amount": 2_000_000, "max_amount": 30_000_000, "annual_interest_rate": "0.12"}


@pytest.fixture(scope="module")
def gateway():
    with httpx.Client(base_url=os.getenv("F168_GATEWAY_URL", "http://gateway:8080"), trust_env=False, timeout=15) as http:
        yield http


@pytest.fixture(scope="module")
def admin(gateway):
    return login(gateway, "admin")


@pytest.fixture(scope="module")
def customer(gateway):
    return login(gateway, "b")


@pytest.fixture(scope="module")
def patch_target(gateway, admin):
    response = gateway.post(ADMIN_PRODUCTS, headers=admin, json={**PRODUCT, "allowed_terms_months": [3], "is_active": False})
    assert response.status_code == 201
    return response.json()["id"]


@pytest.mark.parametrize("terms", [[3], [6, 12], [3, 6, 12]])
def test_product_create_and_patch_valid(gateway, admin, patch_target, terms):
    created = gateway.post(ADMIN_PRODUCTS, headers=admin, json={**PRODUCT, "allowed_terms_months": terms})
    assert created.status_code == 201 and created.json()["allowed_terms_months"] == terms
    for body in ({"allowed_terms_months": terms}, {"name": "BR-01 giữ kỳ hạn"}):
        changed = gateway.patch(f"{ADMIN_PRODUCTS}/{patch_target}", headers=admin, json=body)
        assert changed.status_code == 200
        assert changed.json()["allowed_terms_months"] == terms and changed.json()["is_active"] is False


@pytest.mark.parametrize("terms", [[], [5], [3, 24], [3, 3], [0], [-3], [3.5], ["3"], [True], None])
def test_product_rejects_invalid_terms_without_writes(gateway, admin, patch_target, terms):
    with SessionLocal() as db:
        total = db.scalar(select(func.count()).select_from(LoanProduct))
        snapshot = list(db.get(LoanProduct, UUID(patch_target)).allowed_terms_months)
    expect_error(gateway.post(ADMIN_PRODUCTS, headers=admin, json={**PRODUCT, "allowed_terms_months": terms}),
                 422, "VALIDATION_ERROR")
    expect_error(gateway.patch(f"{ADMIN_PRODUCTS}/{patch_target}", headers=admin, json={"allowed_terms_months": terms}),
                 422, "VALIDATION_ERROR")
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LoanProduct)) == total
        assert db.get(LoanProduct, UUID(patch_target)).allowed_terms_months == snapshot


@pytest.fixture(scope="module")
def legacy_product():
    with SessionLocal.begin() as db:
        product = LoanProduct(**PRODUCT, allowed_terms_months=[3, 5, 24])
        db.add(product)
        db.flush()
        return product.id


@pytest.mark.parametrize("term", [5, 24, 12])
def test_positive_terms_rejected_by_policy(gateway, customer, legacy_product, term):
    product = legacy_product if term != 12 else ZERO_INTEREST_PRODUCT_ID
    path = f"{API}/loan-products/{product}/preview"
    start = current_counts()
    body = application_payload(6_000_000, term, product)
    preview = {key: value for key, value in body.items() if key != "product_id"}
    expect_error(gateway.post(path, json=preview), 400, "TERM_NOT_ALLOWED")
    assert current_counts() == start
    response = gateway.post(API + "/loan-applications", headers=customer, json=body)
    assert response.status_code == 201
    detail = response.json()
    assert (detail["status"], detail["rejection_code"], detail["loan_id"], detail["schedule"]) == (
        "REJECTED", "TERM_NOT_ALLOWED", None, None)
    assert current_counts() == (start[0] + 1, *start[1:])
    assert gateway.get(f"{API}/loan-applications/{detail['id']}", headers=customer).json()["status"] == "REJECTED"


@pytest.mark.parametrize("term", [0, -3, 3.5, "3", True])
def test_malformed_loan_terms_still_422(gateway, customer, legacy_product, term):
    start = current_counts()
    body = application_payload(6_000_000, term, legacy_product)
    expect_error(gateway.post(f"{API}/loan-products/{legacy_product}/preview",
                             json={key: value for key, value in body.items() if key != "product_id"}),
                 422, "VALIDATION_ERROR")
    expect_error(gateway.post(API + "/loan-applications", headers=customer, json=body), 422, "VALIDATION_ERROR")
    assert current_counts() == start


def test_legacy_product_patch_and_old_loan_snapshot(gateway, internal, admin, legacy_product):
    rate = Decimal("0.12")
    user_id = uuid4()
    now = utc_now()
    start = business_date(now) - timedelta(days=100)
    rows = calculate_installment_schedule(6_000_000, 5, rate, start)
    with SessionLocal.begin() as db:
        body = ApplicationRequest.model_validate(application_payload(6_000_000, 5, legacy_product))
        application = make_application(user_id, body, rate)
        loan = store_approved_loan(db, application, start, rows, now)
        loan_id, app_id = loan.id, application.id
        first = db.scalar(select(Installment).where(Installment.loan_id == loan_id, Installment.installment_number == 1))
        installment_id = first.id
    rename = gateway.patch(f"{ADMIN_PRODUCTS}/{legacy_product}", headers=admin, json={"name": "BR-01 legacy"})
    assert rename.status_code == 200 and rename.json()["allowed_terms_months"] == [3, 5, 24]
    update = gateway.patch(f"{ADMIN_PRODUCTS}/{legacy_product}", headers=admin,
                           json={"annual_interest_rate": "0.08", "allowed_terms_months": [3, 6]})
    assert update.status_code == 200
    previous = gateway.get(f"{API}/loan-applications/{app_id}", headers=admin).json()
    assert previous["term_months"] == 5 and len(previous["schedule"]) == 5
    assert Decimal(previous["annual_interest_rate_snapshot"]) == rate
    item = internal.get(f"{API}/internal/installments/{installment_id}", headers=internal_headers())
    assert item.status_code == 200 and item.json()["is_payable"]
    settled = internal.post(f"{API}/internal/installments/{installment_id}/settlements", headers=internal_headers(),
                            json={"operation_id": str(uuid4()), "payment_transaction_id": str(uuid4()),
                                  "user_id": str(user_id), "amount": rows[0].total_due})
    assert settled.status_code == 201
    assert settled.json()["outstanding_principal"] == 6_000_000 - rows[0].principal_due
    with SessionLocal() as db:
        assert db.get(LoanApplication, app_id).term_months == 5
        assert db.get(Installment, installment_id).status == "PAID"
