"""BR-02/03: User API qua Gateway thật, hồ sơ synthetic trên DB test riêng."""

import os
from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import User, UserProfile
from app.security import password_hash
from tests.test_phase2 import AUTH, ME, PASSWORD, assert_error, auth_headers
from tests.test_phase2 import client, email_for_test, smtp, verified_customer

pytestmark = pytest.mark.skipif(os.getenv("F168_PHASE52_ISOLATED") != "1", reason="Cần project kiểm thử riêng.")
ADDRESS = "12 Đường Minh Họa, Phường Mẫu"


@pytest.fixture(scope="module")
def gateway():
    base_url = os.getenv("F168_GATEWAY_URL", "http://gateway:8080")
    with httpx.Client(base_url=base_url, timeout=15, trust_env=False) as http:
        yield http


@pytest.fixture(scope="module")
def accounts(gateway):
    """Tạo ba account thử, để runner dọn project sau cùng."""
    headers = []
    stored_hash = password_hash.hash(PASSWORD)
    for role in ("CUSTOMER", "CUSTOMER", "ADMIN"):
        email = f"phase52-{uuid4().hex}@example.com"
        with SessionLocal.begin() as db:
            user = User(email=email, password_hash=stored_hash, role=role, status="ACTIVE", email_verified=True)
            db.add(user)
            db.flush()
            db.add(UserProfile(user_id=user.id, full_name="Hồ sơ kiểm thử"))
        response = gateway.post(AUTH + "/login", data={"username": email, "password": PASSWORD})
        assert response.status_code == 200
        headers.append(auth_headers(response.json()["access_token"]))
    return headers


def test_register_verify_login_with_old_payload(client, email_for_test, smtp):
    headers = verified_customer(client, email_for_test(), smtp[1])
    response = client.get(ME, headers=headers)
    assert response.status_code == 200
    assert response.json()["date_of_birth"] is None and response.json()["address"] is None
    assert set(response.json()) == {"user_id", "email", "full_name", "phone", "date_of_birth", "address", "updated_at"}


def test_update_separately_together_and_clear(gateway, accounts):
    headers = accounts[0]
    old = gateway.get(ME, headers=headers).json()
    assert old["date_of_birth"] is None and old["address"] is None

    response = gateway.patch(ME, headers=headers, json={"date_of_birth": "2004-02-29"})
    assert response.status_code == 200 and response.json()["date_of_birth"] == "2004-02-29"
    assert response.json()["address"] is None
    response = gateway.patch(ME, headers=headers, json={"address": "  " + ADDRESS + "  "})
    assert response.status_code == 200 and response.json()["address"] == ADDRESS
    assert response.json()["date_of_birth"] == "2004-02-29"

    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    combined = {
        "date_of_birth": today.isoformat(), "address": "ấ" * 255,
        "phone": "0900000000", "full_name": "Tên minh họa mới",
    }
    response = gateway.patch(ME, headers=headers, json=combined)
    assert response.status_code == 200
    record = gateway.get(ME, headers=headers).json()
    assert {key: record[key] for key in combined} == combined
    with SessionLocal() as db:
        profile = db.scalar(select(UserProfile).join(User).where(User.email == old["email"]))
        assert profile.date_of_birth == today and profile.address == combined["address"]

    cleared = gateway.patch(ME, headers=headers, json={"phone": None, "date_of_birth": None, "address": None})
    assert cleared.status_code == 200
    assert all(cleared.json()[key] is None for key in ("phone", "date_of_birth", "address"))
    assert cleared.json()["full_name"] == combined["full_name"]
    assert cleared.json()["email"] == old["email"] and cleared.json()["user_id"] == old["user_id"]


@pytest.mark.parametrize("field,value", [
    ("date_of_birth", "2001-02-29"), ("date_of_birth", "2004-2-29"),
    ("date_of_birth", "2004-02-29T00:00:00Z"), ("date_of_birth", " 2004-02-29"),
    ("date_of_birth", "0000-01-01"), ("date_of_birth", 1078012800), ("date_of_birth", True),
    ("address", ""), ("address", "  "), ("address", 12), ("address", ["Địa chỉ"]),
    ("address", "X" * 256), ("address", "Đường\nPhường"), ("address", "Đường\u0085Phường"),
    ("address", "\tĐường"), ("address", "Đường\u0000Phường"),
    ("email", "other@example.com"), ("full_name", None), ("role", "ADMIN"),
    ("password", "outside-scope"), ("unexpected", True),
])
def test_invalid_patch_is_atomic(gateway, accounts, field, value):
    headers = accounts[0]
    before = gateway.get(ME, headers=headers).json()
    payload = {"phone": "0900000100", field: value}
    assert_error(gateway.patch(ME, headers=headers, json=payload), 422, "VALIDATION_ERROR")
    assert gateway.get(ME, headers=headers).json() == before


def test_vietnam_tomorrow_is_rejected(gateway, accounts):
    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    future = (today + timedelta(days=1)).isoformat()
    assert_error(gateway.patch(ME, headers=accounts[0], json={"date_of_birth": future}), 422, "VALIDATION_ERROR")


def test_profile_access_requires_its_customer(gateway, accounts):
    for method in ("GET", "PATCH"):
        options = {"json": {"address": ADDRESS}} if method == "PATCH" else {}
        assert_error(gateway.request(method, ME, **options), 401, "INVALID_TOKEN")
        assert_error(gateway.request(method, ME, headers=auth_headers("invalid"), **options), 401, "INVALID_TOKEN")
        assert_error(gateway.request(method, ME, headers=accounts[2], **options), 403, "CUSTOMER_REQUIRED")

    before = gateway.get(ME, headers=accounts[1]).json()
    result = gateway.patch(ME, headers=accounts[0], json={"address": ADDRESS})
    assert result.status_code == 200 and result.json()["user_id"] != before["user_id"]
    assert_error(gateway.patch(ME, headers=accounts[0], json={"user_id": before["user_id"], "address": ADDRESS}),
                 422, "VALIDATION_ERROR")
    assert gateway.get(ME, headers=accounts[1]).json() == before


def test_openapi_exposes_nullable_date_and_address(gateway):
    document = gateway.get("/openapi/user.json").json()
    components = document["components"]["schemas"]
    for name in ("ProfilePatchRequest", "ProfileResponse"):
        fields = components[name]["properties"]
        assert {"type": "string", "format": "date"} in fields["date_of_birth"]["anyOf"]
        assert {"type": "null"} in fields["date_of_birth"]["anyOf"]
        assert {"type": "null"} in fields["address"]["anyOf"]
        assert fields["date_of_birth"]["examples"] == ["2003-06-15", None]
    register_fields = components["RegisterRequest"]["properties"]
    assert set(register_fields) == {"email", "password", "full_name"}
