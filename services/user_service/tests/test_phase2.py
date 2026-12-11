"""Kiểm User Service bằng FastAPI/HTTPX và PostgreSQL thật, chỉ thay kết nối SMTP."""
import os
import smtplib
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event
from uuid import UUID, uuid4

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import delete, func, inspect, select

from app.database import SessionLocal, engine
from app.dependencies import require_admin
from app.errors import configure_http
from app.main import app
from app.models import EMAIL_VERIFICATION, OtpCode, RefreshToken, User, UserProfile, utc_now
from app.schemas import normalize_email
from app.security import password_hash
from app.services import mailer, otp_service
from seed import seed_admin

AUTH = "/api/v1/auth"
ME = "/api/v1/users/me"
INTERNAL = "/api/v1/internal/users"
PASSWORD = "f168-test-password"


@pytest.fixture
def client():
    with TestClient(app) as http:
        yield http


@pytest.fixture
def email_for_test(client):
    """Dọn đúng UUID của các email sinh cho ca test, theo thứ tự FK."""
    created_emails = []

    def create():
        email = f"phase2-{uuid4().hex}@example.com"
        created_emails.append(email)
        return email

    yield create
    with SessionLocal.begin() as db:
        user_ids = db.scalars(select(User.id).where(User.email.in_(created_emails))).all()
        for table in (OtpCode, RefreshToken, UserProfile):
            db.execute(delete(table).where(table.user_id.in_(user_ids)))
        db.execute(delete(User).where(User.id.in_(user_ids)))


@pytest.fixture
def smtp(monkeypatch):
    """Exercise EmailMessage, TLS context và login của mailer, chặn việc gửi thư ra ngoài."""
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "465")
    monkeypatch.setenv("SMTP_TIMEOUT_SECONDS", "10")
    monkeypatch.setenv("SMTP_USERNAME", "test-sender@example.com")
    monkeypatch.setenv("SMTP_APP_PASSWORD", "test-secret-smtp")
    messages = []

    class FakeSMTP:
        on_send = None

        def __init__(self, host, port, *, timeout, context):
            assert (host, port, timeout) == ("smtp.gmail.com", 465, 10)
            assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def login(self, username, password):
            assert username == "test-sender@example.com"
            assert password == "test-secret-smtp"

        def send_message(self, message):
            assert message["From"] == "test-sender@example.com"
            assert "Mã xác minh" in message["Subject"]
            otp = message.get_content().split(" là ")[1].split(".")[0]
            assert len(otp) == 6 and otp.isascii() and otp.isdigit()
            messages.append((str(message["To"]), otp))
            if FakeSMTP.on_send is not None:
                FakeSMTP.on_send(otp)

    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", FakeSMTP)
    return FakeSMTP, messages


def register(client, email, **fields):
    data = {"email": email, "password": PASSWORD, "full_name": "Khách F168"}
    data.update(fields)
    return client.post(AUTH + "/register", json=data)


def verify(client, email, otp, purpose=EMAIL_VERIFICATION):
    return client.post(AUTH + "/verify-email", json={"email": email, "otp": otp, "purpose": purpose})


def login(client, email, password=PASSWORD):
    return client.post(AUTH + "/login", data={"username": email, "password": password})


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def assert_error(response, status, code):
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == code
    assert error["details"] == {}
    assert error["request_id"] == response.headers["X-Request-ID"]


def latest_challenge(db, email):
    query = (
        select(OtpCode).join(User).where(User.email == email)
        .order_by(OtpCode.created_at.desc()).limit(1)
    )
    return db.scalars(query).one()


def age_latest(email, **offset):
    with SessionLocal.begin() as db:
        latest_challenge(db, email).created_at = utc_now() - timedelta(**offset)


def verified_customer(client, email, messages):
    assert register(client, email).status_code == 201
    assert verify(client, email, messages[-1][1]).status_code == 200
    response = login(client, email)
    assert response.status_code == 200
    return auth_headers(response.json()["access_token"])


def test_schema_contains_four_tables_with_constraints(client):
    schema = inspect(engine)
    assert set(schema.get_table_names()) == {"users", "user_profiles", "otp_codes", "refresh_tokens"}
    assert any(entry["column_names"] == ["email"] for entry in schema.get_unique_constraints("users"))
    assert any(
        entry["column_names"] == ["user_id"]
        for entry in schema.get_unique_constraints("user_profiles")
    )
    for table in ("user_profiles", "otp_codes", "refresh_tokens"):
        (foreign_key,) = schema.get_foreign_keys(table)
        assert foreign_key["referred_table"] == "users"
        assert foreign_key["constrained_columns"] == ["user_id"]
    assert {c["name"] for c in schema.get_check_constraints("users")} == {"ck_users_role", "ck_users_status"}
    assert {c["name"] for c in schema.get_check_constraints("otp_codes")} == {"ck_otp_codes_attempts"}
    for table, name in (("users", "created_at"), ("otp_codes", "expires_at")):
        column = next(item for item in schema.get_columns(table) if item["name"] == name)
        assert column["type"].timezone and not column["nullable"]


def test_register_verify_login_profile(client, email_for_test, smtp, monkeypatch):
    _, messages = smtp
    email = email_for_test()
    # Ép lần sinh mã duy nhất để chứng minh giữ được số 0 đầu.
    monkeypatch.setattr(otp_service.secrets, "randbelow", lambda bound: 12345)
    created = register(client, " " + email.upper() + " ", full_name="  Nguyễn Văn A  ")
    assert created.status_code == 201
    body = created.json()
    assert set(body) == {"user_id", "email", "purpose", "expires_at"}
    assert (body["email"], body["purpose"]) == (email, EMAIL_VERIFICATION)
    assert messages == [(email, "012345")]
    assert PASSWORD not in created.text and '"012345"' not in created.text

    with SessionLocal() as db:
        user = db.get(User, UUID(body["user_id"]))
        assert (user.role, user.status, user.email_verified) == ("CUSTOMER", "ACTIVE", False)
        assert user.password_hash.startswith("$argon2id$")
        assert password_hash.verify(PASSWORD, user.password_hash)
        challenge = latest_challenge(db, email)
        assert challenge.otp_hash.startswith("$argon2id$")
        assert password_hash.verify("012345", challenge.otp_hash)
        assert challenge.expires_at - challenge.created_at == timedelta(minutes=5)
        assert (challenge.attempts, challenge.consumed) == (0, False)

    assert_error(login(client, email), 403, "EMAIL_NOT_VERIFIED")
    verified = verify(client, " " + email.upper(), "012345")
    assert verified.json() == {"user_id": body["user_id"], "status": "ACTIVE", "email_verified": True}
    with SessionLocal() as db:
        assert db.get(User, UUID(body["user_id"])).email_verified
        assert latest_challenge(db, email).consumed
        assert db.scalar(select(func.count()).select_from(RefreshToken).where(
            RefreshToken.user_id == UUID(body["user_id"]),
        )) == 0
    assert_error(verify(client, email, "012345"), 409, "EMAIL_ALREADY_VERIFIED")
    assert_error(client.post(AUTH + "/resend-verification", json={"email": email}), 409, "EMAIL_ALREADY_VERIFIED")
    response = login(client, " " + email.upper())
    assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
    assert set(response.json()) == {"access_token", "token_type"}
    assert response.json()["token_type"] == "bearer"
    token = response.json()["access_token"]
    claims = jwt.decode(token, os.environ["JWT_SECRET_KEY"], algorithms=["HS256"])
    assert claims["sub"] == body["user_id"] and claims["role"] == "CUSTOMER"
    assert claims["exp"] - claims["iat"] == 3600
    profile = client.get(ME, headers=auth_headers(token))
    assert profile.status_code == 200
    assert profile.json()["full_name"] == "Nguyễn Văn A"
    assert profile.json()["phone"] is None


def test_duplicate_email_after_normalization(client, email_for_test, smtp):
    _, messages = smtp
    assert normalize_email(" A+tag@faß.de ") == "a+tag@xn--fa-hia.de"
    email = email_for_test()
    assert register(client, email).status_code == 201
    assert_error(register(client, "  " + email.upper()), 409, "EMAIL_ALREADY_REGISTERED")
    assert len(messages) == 1


@pytest.mark.parametrize("bad_email", ["bad-email", "a..b@example.com", "a@-example.com", "a@localhost"])
def test_rejects_invalid_email(client, smtp, bad_email):
    assert_error(register(client, bad_email), 422, "VALIDATION_ERROR")
    assert smtp[1] == []


def test_rejects_short_password_and_invalid_otp_without_echo(client, email_for_test, smtp, caplog):
    email = email_for_test()
    request_id = str(uuid4())
    bad_password = "Priv123"
    invalid = client.post(AUTH + "/register", headers={"X-Request-ID": request_id}, json={
        "email": email, "password": bad_password, "full_name": "X",
    })
    assert_error(invalid, 422, "VALIDATION_ERROR")
    assert invalid.headers["X-Request-ID"] == request_id
    assert bad_password not in invalid.text and bad_password not in caplog.text
    assert_error(verify(client, email, "1234567"), 422, "VALIDATION_ERROR")
    assert_error(verify(client, email, "012345", purpose="PAYMENT"), 422, "VALIDATION_ERROR")
    assert smtp[1] == []


def test_wrong_otp_persists_attempts_and_locks_out(client, email_for_test, smtp):
    email = email_for_test()
    assert register(client, email).status_code == 201
    correct_otp = smtp[1][-1][1]
    wrong_otp = "999999" if correct_otp != "999999" else "000000"
    for attempts in range(1, 6):
        assert_error(verify(client, email, wrong_otp), 400, "INVALID_OTP")
        with SessionLocal() as db:
            challenge = latest_challenge(db, email)
            assert challenge.attempts == attempts and not challenge.consumed
    assert_error(verify(client, email, correct_otp), 400, "OTP_ATTEMPTS_EXCEEDED")
    with SessionLocal() as db:
        assert latest_challenge(db, email).attempts == 5


def test_expired_otp_and_resend_invalidates_previous(client, email_for_test, smtp, monkeypatch):
    email = email_for_test()
    codes = iter((11, 22))
    monkeypatch.setattr(otp_service.secrets, "randbelow", lambda bound: next(codes))
    assert register(client, email).status_code == 201
    with SessionLocal.begin() as db:
        challenge = latest_challenge(db, email)
        challenge.expires_at = utc_now() - timedelta(seconds=1)
        original_id = challenge.id
    assert_error(verify(client, email, "000011"), 400, "OTP_EXPIRED")
    assert_error(client.post(AUTH + "/resend-verification", json={"email": email}), 429, "OTP_RESEND_TOO_SOON")
    age_latest(email, seconds=61)
    assert client.post(AUTH + "/resend-verification", json={"email": email.upper()}).status_code == 201
    with SessionLocal() as db:
        original = db.get(OtpCode, original_id)
        assert original.consumed and original.attempts == 0
        assert latest_challenge(db, email).id != original_id
    assert_error(verify(client, email, "000011"), 400, "INVALID_OTP")
    assert verify(client, email, "000022").status_code == 200


def test_smtp_failure_keeps_account_kills_challenge_and_counts_toward_limits(client, email_for_test, smtp, monkeypatch, caplog):
    email = email_for_test()
    fake_smtp, messages = smtp
    fake_time = utc_now()
    monkeypatch.setattr(otp_service, "utc_now", lambda: fake_time)

    def reject_delivery(otp):
        # Kiểm tra challenge đã nhìn thấy từ session độc lập khi SMTP đang chạy.
        with SessionLocal() as db:
            assert not latest_challenge(db, email).consumed
        raise smtplib.SMTPAuthenticationError(535, b"private-smtp-error-marker")

    fake_smtp.on_send = reject_delivery
    request_id = str(uuid4())
    failed = client.post(AUTH + "/register", headers={"X-Request-ID": request_id}, json={
        "email": email, "password": PASSWORD, "full_name": "F168",
    })
    assert_error(failed, 503, "EMAIL_DELIVERY_FAILED")
    assert failed.headers["X-Request-ID"] == request_id
    assert "private-smtp-error-marker" not in failed.text + caplog.text
    assert "test-secret-smtp" not in failed.text + caplog.text
    assert messages[0][1] not in failed.text + caplog.text
    with SessionLocal() as db:
        challenge = latest_challenge(db, email)
        assert challenge.consumed
        assert db.scalar(select(UserProfile.id).where(UserProfile.user_id == challenge.user_id)) is not None
        assert not db.get(User, challenge.user_id).email_verified
    assert_error(verify(client, email, messages[0][1]), 409, "OTP_ALREADY_USED")
    assert_error(client.post(AUTH + "/resend-verification", json={"email": email}), 429, "OTP_RESEND_TOO_SOON")

    for _ in range(4):
        fake_time += timedelta(seconds=61)
        assert_error(client.post(AUTH + "/resend-verification", json={"email": email}), 503, "EMAIL_DELIVERY_FAILED")
    fake_time += timedelta(seconds=61)
    assert_error(client.post(AUTH + "/resend-verification", json={"email": email}), 429, "OTP_RATE_LIMIT")
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(OtpCode).join(User).where(User.email == email)) == 5

    # Ra khỏi cửa sổ 15 phút, chỉ OTP mới có thể được xác minh.
    fake_time += timedelta(minutes=15)
    fake_smtp.on_send = None
    assert client.post(AUTH + "/resend-verification", json={"email": email}).status_code == 201
    assert verify(client, email, messages[-1][1]).status_code == 200


def test_failure_before_commit_rolls_back_user_profile_and_otp(client, email_for_test, smtp, monkeypatch):
    email = email_for_test()
    create_challenge = otp_service.create_email_challenge

    def fail_after_flush(db, user):
        challenge, _ = create_challenge(db, user)
        assert db.get(OtpCode, challenge.id) is not None
        raise RuntimeError("pre-commit failure marker")

    with monkeypatch.context() as context:
        context.setattr(otp_service, "create_email_challenge", fail_after_flush)
        with TestClient(app, raise_server_exceptions=False) as http:
            assert_error(register(http, email), 500, "INTERNAL_ERROR")

    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.email == email)) is None
    assert smtp[1] == []
    assert register(client, email).status_code == 201
    assert len(smtp[1]) == 1


def test_missing_smtp_credentials_fail_closed(client, email_for_test, smtp, monkeypatch):
    monkeypatch.delenv("SMTP_APP_PASSWORD")
    email = email_for_test()
    assert_error(register(client, email), 503, "EMAIL_DELIVERY_FAILED")
    assert smtp[1] == []
    with SessionLocal() as db:
        assert latest_challenge(db, email).consumed


def run_two_requests(send):
    """Hai HTTPX TestClient độc lập, đi vào app cùng lúc."""
    begin = Barrier(2)

    def worker():
        http = TestClient(app)
        try:
            begin.wait(timeout=10)
            return send(http)
        finally:
            http.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(worker)
        second = pool.submit(worker)
        return first.result(timeout=20), second.result(timeout=20)


def test_concurrent_registration_has_one_account_and_challenge(client, email_for_test, smtp):
    email = email_for_test()
    responses = run_two_requests(lambda http: register(http, email))
    assert sorted(response.status_code for response in responses) == [201, 409]
    assert len(smtp[1]) == 1
    with SessionLocal() as db:
        user = db.scalars(select(User).where(User.email == email)).one()
        assert db.scalars(select(UserProfile).where(UserProfile.user_id == user.id)).one()
        assert db.scalars(select(OtpCode).where(OtpCode.user_id == user.id)).one()


def test_concurrent_resend_creates_only_one_new_challenge(client, email_for_test, smtp):
    email = email_for_test()
    assert register(client, email).status_code == 201
    age_latest(email, seconds=61)
    responses = run_two_requests(lambda http: http.post(AUTH + "/resend-verification", json={"email": email}))
    assert sorted(response.status_code for response in responses) == [201, 429]
    limited = next(response for response in responses if response.status_code == 429)
    assert_error(limited, 429, "OTP_RESEND_TOO_SOON")
    assert len(smtp[1]) == 2
    with SessionLocal() as db:
        codes = db.scalars(select(OtpCode).join(User).where(User.email == email).order_by(OtpCode.created_at)).all()
        assert len(codes) == 2 and codes[0].consumed and not codes[1].consumed


def test_concurrent_verify_succeeds_once(client, email_for_test, smtp):
    email = email_for_test()
    assert register(client, email).status_code == 201
    otp = smtp[1][-1][1]
    responses = run_two_requests(lambda http: verify(http, email, otp))
    assert sorted(response.status_code for response in responses) == [200, 409]
    with SessionLocal() as db:
        challenge = latest_challenge(db, email)
        assert challenge.consumed and db.get(User, challenge.user_id).email_verified


def test_late_smtp_failure_does_not_invalidate_new_resend(client, email_for_test, smtp, monkeypatch):
    email = email_for_test()
    fake_smtp, messages = smtp
    sending_old = Event()
    release_old = Event()
    fake_time = utc_now()
    monkeypatch.setattr(otp_service, "utc_now", lambda: fake_time)
    codes = iter((111, 222))
    monkeypatch.setattr(otp_service.secrets, "randbelow", lambda bound: next(codes))

    def fail_first(otp):
        if otp == "000111":
            sending_old.set()
            assert release_old.wait(timeout=10)
            raise OSError("late test SMTP failure")

    fake_smtp.on_send = fail_first
    with ThreadPoolExecutor(max_workers=1) as pool:
        first_request = pool.submit(register, client, email)
        try:
            assert sending_old.wait(timeout=10)
            fake_time += timedelta(seconds=61)
            with TestClient(app) as second_client:
                sent = second_client.post(AUTH + "/resend-verification", json={"email": email})
                assert sent.status_code == 201 and not release_old.is_set()
        finally:
            release_old.set()
        assert_error(first_request.result(timeout=10), 503, "EMAIL_DELIVERY_FAILED")
    with SessionLocal() as db:
        challenge = latest_challenge(db, email)
        assert not challenge.consumed
        assert password_hash.verify(messages[-1][1], challenge.otp_hash)
    assert verify(client, email, messages[-1][1]).status_code == 200


def test_late_smtp_failure_keeps_successful_verification(client, email_for_test, smtp):
    email = email_for_test()
    fake_smtp, _ = smtp
    sending = Event()
    release = Event()
    submitted_codes = []

    def fail_after_verify(otp):
        submitted_codes.append(otp)
        sending.set()
        assert release.wait(timeout=10)
        raise OSError("post-delivery test disconnect")

    fake_smtp.on_send = fail_after_verify
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(register, client, email)
        try:
            assert sending.wait(timeout=10)
            with TestClient(app) as second_client:
                assert verify(second_client, email, submitted_codes[0]).status_code == 200
        finally:
            release.set()
        assert_error(first.result(timeout=10), 503, "EMAIL_DELIVERY_FAILED")
    with SessionLocal() as db:
        challenge = latest_challenge(db, email)
        assert challenge.consumed and db.get(User, challenge.user_id).email_verified


def test_profile_ownership_patch_and_forbidden_fields(client, email_for_test, smtp):
    email_a, email_b = email_for_test(), email_for_test()
    messages = smtp[1]
    bearer_a = verified_customer(client, email_a, messages)
    bearer_b = verified_customer(client, email_b, messages)
    profile_b = client.get(ME, headers=bearer_b).json()
    b_id = profile_b["user_id"]

    assert_error(client.patch(ME, headers=bearer_a, json={"user_id": b_id, "full_name": "B"}), 422, "VALIDATION_ERROR")
    for field, value in (("role", "ADMIN"), ("status", "INACTIVE"), ("email_verified", False),
                         ("full_name", None), ("phone", "a" * 21)):
        assert_error(client.patch(ME, headers=bearer_a, json={field: value}), 422, "VALIDATION_ERROR")
    updated = client.patch(ME, headers=bearer_a, json={"full_name": "  Tên mới ", "phone": "0901234567"})
    assert updated.status_code == 200
    assert updated.json()["email"] == email_a and updated.json()["user_id"] != b_id
    assert updated.json()["full_name"] == "Tên mới" and updated.json()["phone"] == "0901234567"
    assert client.patch(ME, headers=bearer_a, json={"phone": None}).json()["phone"] is None
    assert client.get(ME, headers=bearer_b).json() == profile_b
    assert_error(client.get(f"/api/v1/users/{b_id}", headers=bearer_a), 404, "NOT_FOUND")


def test_login_and_token_deactivate_immediately(client, email_for_test, smtp):
    email = email_for_test()
    headers = verified_customer(client, email, smtp[1])
    assert_error(login(client, email, "wrong-password"), 401, "INVALID_CREDENTIALS")
    assert_error(login(client, email_for_test()), 401, "INVALID_CREDENTIALS")
    user_id = UUID(client.get(ME, headers=headers).json()["user_id"])
    with SessionLocal.begin() as db:
        db.get(User, user_id).status = "INACTIVE"
    assert_error(login(client, email), 403, "ACCOUNT_INACTIVE")
    assert_error(client.get(ME, headers=headers), 403, "ACCOUNT_INACTIVE")
    with SessionLocal.begin() as db:
        user = db.get(User, user_id)
        user.status = "ACTIVE"
        user.email_verified = False
    assert_error(client.get(ME, headers=headers), 403, "EMAIL_NOT_VERIFIED")


@pytest.mark.parametrize("kind", [
    "missing", "signature", "algorithm", "expired", "role", "role_mismatch", "sub", "missing_iat",
])
def test_invalid_jwt_rejected(client, kind, email_for_test, smtp):
    customer_headers = verified_customer(client, email_for_test(), smtp[1])
    profile = client.get(ME, headers=customer_headers)
    assert profile.status_code == 200
    now = int(utc_now().timestamp())
    claims = {"sub": profile.json()["user_id"], "role": "CUSTOMER", "iat": now, "exp": now + 3600}
    key = os.environ["JWT_SECRET_KEY"]
    algorithm = "HS256"
    if kind == "signature":
        key = "different-key-for-test-only"
    elif kind == "algorithm":
        algorithm = "HS384"
    elif kind == "expired":
        claims.update(iat=now - 7200, exp=now - 3600)
    elif kind == "role":
        claims["role"] = "UNKNOWN"
    elif kind == "role_mismatch":
        claims["role"] = "ADMIN"
    elif kind == "sub":
        claims["sub"] = "not-a-uuid"
    elif kind == "missing_iat":
        del claims["iat"]
    token = jwt.encode(claims, key, algorithm=algorithm)
    headers = {} if kind == "missing" else auth_headers(token)
    response = client.get(ME, headers=headers)
    assert_error(response, 401, "INVALID_TOKEN")
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert token not in response.text


def test_internal_contract_active_verified_gates_and_auth(client, email_for_test, smtp):
    email = email_for_test()
    user_id = UUID(register(client, email).json()["user_id"])
    base = f"{INTERNAL}/{user_id}"
    token_header = {"X-Internal-Token": os.environ["INTERNAL_TOKEN"]}
    for suffix in ("verification", "verified-email"):
        assert_error(client.get(f"{base}/{suffix}"), 403, "INVALID_INTERNAL_TOKEN")
        assert_error(client.get(f"{base}/{suffix}", headers={"X-Internal-Token": "wrong"}), 403, "INVALID_INTERNAL_TOKEN")
    assert client.get(base + "/verification", headers=token_header).json() == {
        "user_id": str(user_id), "status": "ACTIVE", "email_verified": False,
    }
    assert_error(client.get(base + "/verified-email", headers=token_header), 403, "EMAIL_NOT_VERIFIED")
    assert verify(client, email, smtp[1][-1][1]).status_code == 200
    result = client.get(base + "/verified-email", headers=token_header)
    assert result.status_code == 200 and result.json() == {"user_id": str(user_id), "email": email}
    with SessionLocal.begin() as db:
        db.get(User, user_id).status = "INACTIVE"
    assert client.get(base + "/verification", headers=token_header).json()["status"] == "INACTIVE"
    assert_error(client.get(base + "/verified-email", headers=token_header), 403, "ACCOUNT_INACTIVE")
    assert_error(client.get(f"{INTERNAL}/{uuid4()}/verification", headers=token_header), 404, "USER_NOT_FOUND")


def test_seed_idempotent_and_admin_dependency(client, email_for_test, smtp):
    admin_email = email_for_test()
    with SessionLocal() as db:
        assert seed_admin(db, admin_email.upper(), PASSWORD)
        assert not seed_admin(db, admin_email, "different-password")
    admin_login = login(client, admin_email)
    assert admin_login.status_code == 200
    assert_error(login(client, admin_email, "different-password"), 401, "INVALID_CREDENTIALS")
    admin_token = admin_login.json()["access_token"]
    claims = jwt.decode(admin_token, os.environ["JWT_SECRET_KEY"], algorithms=["HS256"])
    assert claims["role"] == "ADMIN"
    with SessionLocal() as db:
        assert db.scalars(select(UserProfile).where(UserProfile.user_id == UUID(claims["sub"]))).one()
    assert_error(client.get(ME, headers=auth_headers(admin_token)), 403, "CUSTOMER_REQUIRED")
    customer_email = email_for_test()
    customer_headers = verified_customer(client, customer_email, smtp[1])
    with SessionLocal() as db:
        with pytest.raises(ValueError, match="ADMIN_EMAIL"):
            seed_admin(db, customer_email, PASSWORD)

    probe = FastAPI()
    configure_http(probe)

    @probe.get("/admin-probe")
    def admin_probe(account: User = Depends(require_admin)):
        return {"role": account.role}

    with TestClient(probe) as http:
        assert_error(http.get("/admin-probe", headers=customer_headers), 403, "ADMIN_REQUIRED")
        assert http.get("/admin-probe", headers=auth_headers(admin_token)).json() == {"role": "ADMIN"}
