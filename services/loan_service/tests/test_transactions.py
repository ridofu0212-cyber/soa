import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, event, func, inspect, select
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.errors import ApiError
from app.main import app
from app.models import Installment, Loan, LoanApplication, LoanProduct, SettlementOperation, utc_now
from app.schemas import ApplicationRequest, SettlementRequest
from app.services import loan_service, settlement_service, user_client
from app.services.schedule import business_date, calculate_installment_schedule
from seed import STANDARD_PRODUCT_ID, seed_products

isolated = pytest.mark.skipif(os.getenv("F168_PHASE3_ISOLATED") != "1", reason="Cần project PostgreSQL test riêng.")


@pytest.fixture
def client():
    with TestClient(app) as http:
        yield http


@pytest.fixture
def product_id(client):
    with SessionLocal.begin() as db:
        product = LoanProduct(name="Fixture", min_amount=5_000_000, max_amount=30_000_000,
                              annual_interest_rate=Decimal("0.12"), allowed_terms_months=[3, 6, 12])
        db.add(product)
        db.flush()
        product_id = product.id
    yield product_id
    with SessionLocal.begin() as db:
        loan_ids = select(Loan.id).where(Loan.product_id == product_id)
        installment_ids = select(Installment.id).where(Installment.loan_id.in_(loan_ids))
        db.execute(delete(SettlementOperation).where(SettlementOperation.installment_id.in_(installment_ids)))
        db.execute(delete(Installment).where(Installment.loan_id.in_(loan_ids)))
        db.execute(delete(Loan).where(Loan.product_id == product_id))
        db.execute(delete(LoanApplication).where(LoanApplication.product_id == product_id))
        db.execute(delete(LoanProduct).where(LoanProduct.id == product_id))


def payload(product_id):
    return ApplicationRequest(product_id=product_id, requested_amount=12_000_000, term_months=3)


@isolated
def test_schema_exact_tables_and_index(client):
    schema = inspect(engine)
    assert set(schema.get_table_names()) == {
        "loan_products", "loan_applications", "loans", "installments", "settlement_operations",
    }
    active_index = next(index for index in schema.get_indexes("loans") if index["name"] == "uq_active_loan_per_user")
    assert active_index["unique"] and active_index["column_names"] == ["user_id"]
    assert "ACTIVE" in active_index["dialect_options"]["postgresql_where"]
    keys = [fk["referred_table"] for fk in schema.get_foreign_keys("loans")]
    assert set(keys) == {"loan_products", "loan_applications"}
    settlement_columns = {row["name"] for row in schema.get_columns("settlement_operations")}
    assert settlement_columns == {"id", "operation_id", "installment_id", "amount", "result_status", "result_snapshot", "created_at"}


@isolated
def test_seed_is_idempotent_and_keeps_admin_edit(client):
    with SessionLocal() as db:
        seed_products(db)
        assert seed_products(db) == 0
        product = db.get(LoanProduct, STANDARD_PRODUCT_ID)
        name = product.name
        try:
            product.name = "Fixture Admin edit"
            db.commit()
            assert seed_products(db) == 0
            assert db.get(LoanProduct, STANDARD_PRODUCT_ID).name == "Fixture Admin edit"
        finally:
            product.name = name
            db.commit()


@isolated
def test_application_rollback_after_real_flush(product_id):
    user_id = uuid4()
    with SessionLocal() as db:
        @event.listens_for(db, "before_commit", once=True)
        def fail_after_all_inserts(session: Session):
            assert session.scalar(
                select(func.count()).select_from(Installment).join(Loan).where(Loan.user_id == user_id)
            ) == 3
            raise RuntimeError("fault after application/loan/installment flush")

        with pytest.raises(RuntimeError, match="fault after"):
            loan_service.submit_application(db, user_id, payload(product_id))

    with SessionLocal() as db:
        assert not db.scalar(select(func.count()).select_from(LoanApplication).where(LoanApplication.user_id == user_id))
        assert not db.scalar(select(func.count()).select_from(Loan).where(Loan.user_id == user_id))
        assert not db.scalar(
            select(func.count()).select_from(Installment).join(Loan).where(Loan.user_id == user_id)
        )


@isolated
def test_c3_atomic_index_forces_rejection_after_both_counts_zero(product_id, monkeypatch):
    user_id = uuid4()
    arrive = Barrier(2)
    real_count = loan_service.has_active_loan

    def synchronized_count(db, customer):
        has_active = real_count(db, customer)
        assert not has_active
        arrive.wait(timeout=10)
        return has_active

    monkeypatch.setattr(loan_service, "has_active_loan", synchronized_count)

    def submit():
        with SessionLocal() as db:
            return loan_service.submit_application(db, user_id, payload(product_id))

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(submit), executor.submit(submit)]
        results = [future.result(timeout=20) for future in futures]
    assert sorted(item.status for item in results) == ["APPROVED", "REJECTED"]
    assert next(item for item in results if item.status == "REJECTED").rejection_code == "ACTIVE_LOAN_LIMIT"
    with SessionLocal() as db:
        only_loan = db.scalars(select(Loan).where(Loan.user_id == user_id)).one()
        assert only_loan.status == "ACTIVE"
        assert db.scalar(select(func.count()).select_from(Installment).where(Installment.loan_id == only_loan.id)) == 3
        assert db.scalar(select(func.count()).select_from(LoanApplication).where(LoanApplication.user_id == user_id)) == 2


@isolated
def test_settlement_rolls_back_operation_and_financial_updates(product_id):
    user_id = uuid4()
    with SessionLocal() as db:
        requested = payload(product_id)
        application = loan_service.make_application(user_id, requested, Decimal("0.12"))
        start = business_date() - timedelta(days=125)
        schedule = calculate_installment_schedule(12_000_000, 3, Decimal("0.12"), start)
        loan = loan_service.store_approved_loan(db, application, start, schedule, utc_now())
        loan_id = loan.id
        first = db.scalar(select(Installment).where(Installment.loan_id == loan_id, Installment.installment_number == 1))
        installment_id = first.id
        request = SettlementRequest(operation_id=uuid4(), user_id=user_id, amount=first.total_due,
                                    payment_transaction_id=uuid4())
        db.commit()

    with SessionLocal() as db:
        @event.listens_for(db, "before_commit", once=True)
        def fail_after_operation(session):
            session.flush()
            assert session.scalar(select(SettlementOperation.id).where(SettlementOperation.operation_id == request.operation_id))
            raise RuntimeError("fault after operation flush")

        with pytest.raises(RuntimeError, match="fault after"):
            settlement_service.settle(db, installment_id, request, str(uuid4()))

    with SessionLocal() as db:
        installment = db.get(Installment, installment_id)
        assert installment.status == "UNPAID" and installment.principal_paid == installment.interest_paid == 0
        assert db.get(Loan, loan_id).outstanding_principal == 12_000_000
        assert settlement_service.get_operation(db, request.operation_id) is None
        result, replayed = settlement_service.settle(db, installment_id, request, str(uuid4()))
        assert not replayed and result.outstanding_principal == 8_000_000


def test_user_timeout_has_controlled_status_and_timeout(monkeypatch):
    expected_id = str(uuid4())
    monkeypatch.setenv("INTERNAL_TOKEN", "internal-unit-test-value")

    def mock_transport(request):
        assert request.extensions["timeout"]["read"] == 5
        assert request.headers["X-Request-ID"] == expected_id
        assert request.headers["X-Internal-Token"] == "internal-unit-test-value"
        raise httpx.ReadTimeout("injected timeout")

    original_client = httpx.Client

    def client(*args, **kwargs):
        return original_client(*args, transport=httpx.MockTransport(mock_transport), **kwargs)

    monkeypatch.setattr(user_client.httpx, "Client", client)
    with pytest.raises(ApiError) as failure:
        user_client.require_verified_account(uuid4(), expected_id)
    assert (failure.value.status_code, failure.value.code) == (503, "USER_SERVICE_UNAVAILABLE")
