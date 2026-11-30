"""PostgreSQL thật, thay các biên HTTP/SMTP để điều khiển thứ tự lỗi."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import event, func, inspect, select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal, engine
from app.errors import ApiError
from app.models import PaymentAttempt, PaymentOtp, PaymentTransaction, utc_now
from app.schemas import TransactionRequest, VerifyRequest
from app.services import loan_client, mailer, otp_service, payment_service, user_client


@pytest.fixture
def case(monkeypatch):
    uid, inst, loan = uuid4(), uuid4(), uuid4()
    codes = []
    monkeypatch.setattr(user_client, "verified_email", lambda *_: "test@example.com")
    monkeypatch.setattr(loan_client, "payable", lambda user, item, trace: loan_client.Installment(
        installment_id=item, loan_id=loan, user_id=user, total_due=100, is_payable=True))
    monkeypatch.setattr(mailer, "send_payment_otp", lambda recipient, code: codes.append(code))
    return uid, inst, codes


def send(uid, inst):
    with SessionLocal() as db:
        return otp_service.request_otp(db, uid, inst, str(uuid4()))


def verify(uid, inst, challenge, code):
    with SessionLocal() as db:
        return otp_service.verify(db, uid, VerifyRequest(installment_id=inst, challenge_id=challenge.challenge_id, otp=code))


def ticket(case):
    uid, inst, codes = case
    challenge = send(uid, inst)
    auth = verify(uid, inst, challenge, codes[-1])
    return TransactionRequest(installment_id=inst, payment_authorization=auth.payment_authorization)


def reserve(uid, key, payload):
    with SessionLocal() as db:
        return payment_service.reserve(db, uid, key, payload, str(uuid4()))


def concurrent(call):
    start = Barrier(2)
    def worker(i):
        start.wait(timeout=5)
        try:
            return call(i)
        except ApiError as exc:
            return exc.status_code
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(worker, range(2)))


def test_schema():
    schema = inspect(engine)
    assert set(schema.get_table_names()) == {"payment_attempts", "payment_otps", "payment_transactions"}
    assert schema.get_foreign_keys("payment_otps") == schema.get_foreign_keys("payment_transactions") == []
    assert schema.get_foreign_keys("payment_attempts")[0]["referred_table"] == "payment_transactions"
    for table, columns in [("payment_attempts", ["transaction_id", "attempt_number"]),
                           ("payment_transactions", ["user_id", "idempotency_key"]),
                           ("payment_transactions", ["operation_id"]), ("payment_otps", ["authorization_token"])]:
        assert columns in [c["column_names"] for c in schema.get_unique_constraints(table)]


def test_otp_parallel_first_and_verify(case, monkeypatch):
    uid, inst, codes = case
    monkeypatch.setattr(otp_service.secrets, "randbelow", lambda _: 12)
    responses = concurrent(lambda _: send(uid, inst))
    assert codes == ["000012"] and responses.count(429) == 1
    challenge = next(r for r in responses if r != 429)
    results = concurrent(lambda _: verify(uid, inst, challenge, codes[0]))
    assert results.count(409) == 1 and next(r for r in results if r != 409).payment_authorization.version == 4
    with SessionLocal() as db:
        row = db.get(PaymentOtp, challenge.challenge_id)
        assert row.otp_hash != codes[0] and row.expires_at - row.created_at == timedelta(minutes=5)


def test_attempts_persist_and_bound(case):
    uid, inst, codes = case
    challenge = send(uid, inst)
    for u, i in [(uuid4(), inst), (uid, uuid4())]:
        with pytest.raises(ApiError) as error:
            verify(u, i, challenge, codes[0])
        assert error.value.status_code == 404
    wrong = "000000" if codes[0] != "000000" else "111111"
    for number in range(1, 6):
        with pytest.raises(ApiError):
            verify(uid, inst, challenge, wrong)
        with SessionLocal() as db:
            assert db.get(PaymentOtp, challenge.challenge_id).attempts == number
    with pytest.raises(ApiError):
        verify(uid, inst, challenge, codes[0])


def test_expiry_and_resend(case):
    uid, inst, codes = case
    first = send(uid, inst)
    with SessionLocal.begin() as db:
        row = db.get(PaymentOtp, first.challenge_id)
        row.expires_at = utc_now() - timedelta(seconds=1)
        row.created_at -= timedelta(seconds=61)
    with pytest.raises(ApiError):
        verify(uid, inst, first, codes[0])
    old = ticket(case)
    with SessionLocal.begin() as db:
        row = db.scalar(select(PaymentOtp).where(PaymentOtp.authorization_token == old.payment_authorization))
        row.created_at -= timedelta(seconds=61)
    send(uid, inst)
    with pytest.raises(ApiError):
        reserve(uid, uuid4(), old)
    with SessionLocal() as db:
        assert not db.scalar(select(func.count()).select_from(PaymentOtp).where(
            PaymentOtp.user_id == uid, PaymentOtp.authorization_expires_at.is_not(None)))


def test_cross_installment_rate_and_failed_mail(case, monkeypatch):
    uid, inst, _ = case
    def fail(*args):
        raise mailer.EmailDeliveryError()
    monkeypatch.setattr(mailer, "send_payment_otp", fail)
    for i in range(5):
        with pytest.raises(ApiError) as error:
            send(uid, uuid4())
        assert error.value.status_code == 503
        with pytest.raises(ApiError) as limited:
            send(uid, inst)
        assert limited.value.status_code == 429
        with SessionLocal.begin() as db:
            rows = db.scalars(select(PaymentOtp).where(PaymentOtp.user_id == uid)).all()
            assert len(rows) == i + 1 and all(r.consumed for r in rows)
            for row in rows:
                row.created_at -= timedelta(seconds=61)
    with pytest.raises(ApiError) as limited:
        send(uid, uuid4())
    assert limited.value.status_code == 429


def test_smtp_late_failure_keeps_issued_ticket(case, monkeypatch):
    uid, inst, _ = case
    def delivered_then_error(recipient, code):
        with SessionLocal() as db:
            row = db.scalar(select(PaymentOtp).where(PaymentOtp.user_id == uid))
            challenge = otp_service.Challenge(challenge_id=row.id, expires_at=row.expires_at)
        verify(uid, inst, challenge, code)
        raise mailer.EmailDeliveryError()
    monkeypatch.setattr(mailer, "send_payment_otp", delivered_then_error)
    with pytest.raises(ApiError):
        send(uid, inst)
    with SessionLocal() as db:
        row = db.scalar(select(PaymentOtp).where(PaymentOtp.user_id == uid))
        assert row.consumed and row.authorization_token and row.authorization_expires_at


def test_expired_ticket_rollback_and_key(case):
    uid, inst, codes = case
    payload = ticket(case)
    key = uuid4()
    with SessionLocal() as db:
        def crash(*args):
            raise RuntimeError("test rollback")
        event.listen(db, "after_flush", crash)
        with pytest.raises(RuntimeError):
            payment_service.reserve(db, uid, key, payload, "trace")
    with SessionLocal.begin() as db:
        row = db.scalar(select(PaymentOtp).where(PaymentOtp.authorization_token == payload.payment_authorization))
        assert row and row.authorization_expires_at
        assert not db.scalar(select(PaymentTransaction.id).where(PaymentTransaction.user_id == uid))
        row.authorization_expires_at = utc_now() - timedelta(seconds=1)
    with pytest.raises(ApiError):
        reserve(uid, key, payload)


def test_same_key_competing_valid_tickets(case):
    uid, inst, codes = case
    first = ticket(case)
    with SessionLocal.begin() as db:
        db.scalar(select(PaymentOtp).where(PaymentOtp.user_id == uid)).created_at -= timedelta(seconds=61)
    second = ticket((uid, uuid4(), codes))
    key = uuid4()
    results = concurrent(lambda i: reserve(uid, key, [first, second][i]))
    assert results.count(409) == 1
    with SessionLocal() as db:
        assert len(db.scalars(select(PaymentOtp).where(PaymentOtp.user_id == uid,
                   PaymentOtp.authorization_token.is_not(None))).all()) == 1


def test_late_unknown_preserves_terminal_and_attempt_numbers(case, monkeypatch):
    uid, _, _ = case
    tx, _ = reserve(uid, uuid4(), ticket(case))
    started, release = Event(), Event()
    def settle(inst, payload, trace):
        if trace == "slow":
            started.set()
            assert release.wait(8)
            return "UNKNOWN", "LOAN_RESULT_UNKNOWN"
        return "FAILED", "INSTALLMENT_ALREADY_PAID"
    monkeypatch.setattr(loan_client, "settle", settle)
    def run(trace):
        with SessionLocal() as db:
            return payment_service.process_payment(db, tx, trace)
    with ThreadPoolExecutor(2) as pool:
        slow = pool.submit(run, "slow")
        assert started.wait(8)
        terminal = run("fast")
        release.set()
        assert slow.result() == terminal and terminal.status == "FAILED"
    with SessionLocal() as db:
        rows = db.scalars(select(PaymentAttempt).where(PaymentAttempt.transaction_id == tx)
                          .order_by(PaymentAttempt.attempt_number)).all()
        assert [(r.attempt_number, r.outcome) for r in rows] == [(1, "UNKNOWN"), (2, "FAILED")]


@pytest.mark.parametrize("status,body,outcome", [
    (409, {"error": {"code": "INSTALLMENT_ALREADY_PAID"}}, "FAILED"),
    (403, {"error": {"code": "INVALID_INTERNAL_TOKEN"}}, "UNKNOWN"),
    (500, {"error": {"code": "INSTALLMENT_ALREADY_PAID"}}, "UNKNOWN"),
    (200, {"settlement_status": "SUCCESS"}, "UNKNOWN"),
    (201, {"settlement_status": "SUCCESS", "installment_status": "PAID", "outstanding_principal": 0,
           "principal_paid": 99, "interest_paid": 0}, "UNKNOWN"),
])
def test_settlement_response_contract(monkeypatch, status, body, outcome):
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(status, json=body))
    assert loan_client.settle(uuid4(), {"amount": 100}, "trace")[0] == outcome


@pytest.mark.parametrize("client_function", ["verified_email", "payable"])
def test_dependency_outage(monkeypatch, client_function):
    def down(*args, **kwargs):
        raise httpx.ConnectError("unavailable")
    monkeypatch.setattr(httpx, "get", down)
    with pytest.raises(ApiError) as error:
        if client_function == "verified_email":
            user_client.verified_email(uuid4(), "trace")
        else:
            loan_client.payable(uuid4(), uuid4(), "trace")
    assert error.value.status_code == 503


def test_late_mail_failure_after_resend(case, monkeypatch):
    uid, inst, codes = case
    stored = []
    def resend_then_error(recipient, code):
        with SessionLocal.begin() as db:
            first = db.scalar(select(PaymentOtp).where(PaymentOtp.user_id == uid))
            first.created_at -= timedelta(seconds=61)
        monkeypatch.setattr(mailer, "send_payment_otp", lambda address, new_code: codes.append(new_code))
        stored.append(send(uid, inst))
        raise mailer.EmailDeliveryError()
    monkeypatch.setattr(mailer, "send_payment_otp", resend_then_error)
    with pytest.raises(ApiError):
        send(uid, inst)
    assert verify(uid, inst, stored[0], codes[-1]).payment_authorization


@pytest.mark.parametrize("mutation", ["partial", "unconsumed", "negative"])
def test_db_rejects_invalid_otp(case, mutation):
    uid, inst, codes = case
    challenge = send(uid, inst)
    with pytest.raises(IntegrityError):
        with SessionLocal.begin() as db:
            row = db.get(PaymentOtp, challenge.challenge_id)
            if mutation == "negative":
                row.attempts = -1
            else:
                row.authorization_token = uuid4()
                if mutation == "unconsumed":
                    row.authorization_expires_at = utc_now()


def test_loan_ownership_and_eligibility(monkeypatch):
    uid, inst = uuid4(), uuid4()
    item = {"user_id": str(uid), "loan_id": str(uuid4()), "installment_id": str(inst),
            "total_due": 50, "is_payable": False}
    monkeypatch.setattr(httpx, "get", lambda *a, **kw: httpx.Response(200, json=item))
    for actor, expected in [(uuid4(), 404), (uid, 409)]:
        with pytest.raises(ApiError) as error:
            loan_client.payable(actor, inst, "trace")
        assert error.value.status_code == expected
    item["installment_id"] = str(uuid4())
    with pytest.raises(ApiError) as error:
        loan_client.payable(uid, inst, "trace")
    assert error.value.status_code == 503


def test_authorization_bound_to_user_and_installment(case):
    uid, inst, _ = case
    payload = ticket(case)
    for actor, item in [(uid, uuid4()), (uuid4(), inst)]:
        with pytest.raises(ApiError) as error:
            reserve(actor, uuid4(), payload.model_copy(update={"installment_id": item}))
        assert error.value.code == "INVALID_PAYMENT_AUTHORIZATION"
    assert reserve(uid, uuid4(), payload)[1]


def test_retry_existing_pending_independent_of_account_and_ticket(case, monkeypatch):
    uid, inst, codes = case
    payload = ticket(case)
    key = uuid4()
    tx, created = reserve(uid, key, payload)
    assert created
    def unexpected(*args):
        pytest.fail("Retry không được kiểm lại vé hoặc preflight.")
    monkeypatch.setattr(user_client, "verified_email", unexpected)
    monkeypatch.setattr(loan_client, "payable", unexpected)
    assert reserve(uid, key, payload) == (tx, False)
    calls = []
    def settle(item, data, trace):
        calls.append(dict(data))
        return ("UNKNOWN", "LOAN_RESULT_UNKNOWN") if len(calls) < 3 else ("SUCCESS", None)
    monkeypatch.setattr(loan_client, "settle", settle)
    with SessionLocal() as db:
        first = payment_service.process_payment(db, tx, "one")
        assert first.status == "REQUIRES_RECONCILIATION"
        second_id, created = payment_service.reserve(db, uid, key, payload, "two")
        assert not created
        final = payment_service.process_payment(db, second_id, "two")
        assert final.status == "SUCCESS" and final.operation_id == first.operation_id
    assert len(calls) == 3 and calls[0] == calls[1] == calls[2]
