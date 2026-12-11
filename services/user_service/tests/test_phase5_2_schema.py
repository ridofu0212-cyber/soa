"""DB-01: chạy DDL thực trong schema sinh riêng trên PostgreSQL của project test."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg2.errors import DivisionByZero
from sqlalchemy import DATE, VARCHAR, create_engine, event, inspect, text
from sqlalchemy.schema import CreateSchema, DropSchema

from app import database, main
from app.models import Base, UserProfile
from app.security import password_hash
from seed_demo import seed_customer
from tests.test_phase2 import ME, PASSWORD, auth_headers, login

pytestmark = pytest.mark.skipif(os.getenv("F168_PHASE52_ISOLATED") != "1", reason="Cần project kiểm thử riêng.")
LEGACY_PROFILE = """
CREATE TABLE user_profiles (
    id UUID NOT NULL PRIMARY KEY,
    user_id UUID NOT NULL UNIQUE REFERENCES users (id),
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(20),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


@pytest.fixture
def test_schema(monkeypatch):
    base_engine = database.engine
    schema = f"p52_{uuid4().hex}"
    with base_engine.begin() as connection:
        connection.execute(CreateSchema(schema))

    target_engine = create_engine(base_engine.url, connect_args={"options": f"-c search_path={schema}"},
                                  hide_parameters=True)
    monkeypatch.setattr(database, "engine", target_engine)
    monkeypatch.setattr(main, "engine", target_engine)
    database.SessionLocal.configure(bind=target_engine)
    try:
        yield target_engine
    finally:
        database.SessionLocal.configure(bind=base_engine)
        target_engine.dispose()
        with base_engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))


def legacy_schema(engine):
    prior_tables = [table for name, table in Base.metadata.tables.items() if name != UserProfile.__tablename__]
    with engine.begin() as connection:
        Base.metadata.create_all(connection, tables=prior_tables)
        connection.execute(text(LEGACY_PROFILE))


def audit_profile_schema(engine):
    with engine.connect() as connection:
        schema = inspect(connection)
        assert set(schema.get_table_names()) == {"user_profiles", "users", "otp_codes", "refresh_tokens"}
        columns = {column["name"]: column for column in schema.get_columns("user_profiles")}
        assert set(columns) == {"id", "user_id", "full_name", "phone", "updated_at", "date_of_birth", "address"}
        assert isinstance(columns["date_of_birth"]["type"], DATE)
        assert isinstance(columns["address"]["type"], VARCHAR) and columns["address"]["type"].length == 255
        for name in ("date_of_birth", "address"):
            assert columns[name]["nullable"] and columns[name]["default"] is None
        fk = schema.get_foreign_keys("user_profiles")
        assert len(fk) == 1 and fk[0]["referred_table"] == "users" and fk[0]["constrained_columns"] == ["user_id"]
        assert any(c["column_names"] == ["user_id"] for c in schema.get_unique_constraints("user_profiles"))


def test_empty_database_create_all(test_schema):
    database.initialize_database()
    database.initialize_database()
    audit_profile_schema(test_schema)


def test_upgrade_preserves_identity_login_fields_seed_and_restart(test_schema):
    legacy_schema(test_schema)
    email = "profile-v121@example.com"
    user_id, profile_id = uuid4(), uuid4()
    with test_schema.begin() as connection:
        connection.execute(text("""
            INSERT INTO users (id,email,password_hash,role,status,email_verified)
            VALUES (:id,:email,:password,'CUSTOMER','ACTIVE',true)
        """), {"id": user_id, "email": email, "password": password_hash.hash(PASSWORD)})
        connection.execute(text("""
            INSERT INTO user_profiles (id,user_id,full_name,phone)
            VALUES (:id,:user_id,'Khách trước nâng cấp','0900000000')
        """), {"id": profile_id, "user_id": user_id})
        connection.execute(text("""
            INSERT INTO otp_codes (id,user_id,purpose,otp_hash,expires_at,attempts,consumed)
            VALUES (:id,:user,'EMAIL_VERIFICATION','hash-minh-hoa',now(),2,true)
        """), {"id": uuid4(), "user": user_id})

    profile_query = text("SELECT id,user_id,full_name,phone,updated_at FROM user_profiles")
    def snapshot():
        with test_schema.connect() as connection:
            return tuple(connection.execute(query).one() for query in (
                text("SELECT * FROM users"), profile_query, text("SELECT * FROM otp_codes"),
            ))

    previous = snapshot()
    with TestClient(main.app) as client:
        assert client.get("/health").status_code == 200
        audit_profile_schema(test_schema)
        assert snapshot() == previous
        login_response = login(client, email)
        assert login_response.status_code == 200
        headers = auth_headers(login_response.json()["access_token"])
        response = client.get(ME, headers=headers)
        assert response.status_code == 200
        old = response.json()
        assert (old["user_id"], old["full_name"], old["phone"]) == (str(user_id), "Khách trước nâng cấp", "0900000000")
        assert old["date_of_birth"] is None and old["address"] is None
        saved = client.patch(ME, headers=headers, json={"date_of_birth": "2004-02-29", "address": "Địa chỉ minh họa"})
        assert saved.status_code == 200

    # Khởi động lại app và chạy đúng hàm seed cũ hai lần; dữ liệu người dùng phải giữ nguyên.
    with TestClient(main.app) as client:
        assert client.get("/health").status_code == 200
        assert seed_customer(email, PASSWORD) is False and seed_customer(email, PASSWORD) is False
        assert client.get(ME, headers=headers).json() == saved.json()
    new = snapshot()
    assert new[0] == previous[0] and new[2] == previous[2]
    assert new[1][:4] == previous[1][:4]
    audit_profile_schema(test_schema)


@pytest.mark.parametrize("existing", ["date_of_birth", "address"])
def test_partial_schema_adds_only_missing_column(test_schema, existing):
    legacy_schema(test_schema)
    with test_schema.begin() as connection:
        connection.execute(text(database.PROFILE_DDL[existing]))
    statements = []

    @event.listens_for(test_schema, "before_cursor_execute")
    def record_ddl(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("ALTER TABLE user_profiles"):
            statements.append(statement)

    database.initialize_database()
    database.initialize_database()
    assert statements == [ddl for key, ddl in database.PROFILE_DDL.items() if key != existing]
    audit_profile_schema(test_schema)


@pytest.mark.parametrize("ddl", [
    "ADD COLUMN address TEXT", "ADD COLUMN address VARCHAR(120)",
    "ADD COLUMN address VARCHAR(255) NOT NULL", "ADD COLUMN date_of_birth TIMESTAMP",
    "ADD COLUMN address VARCHAR(255) DEFAULT 'placeholder'",
])
def test_conflict_stops_startup_and_leaves_schema_unchanged(test_schema, ddl):
    legacy_schema(test_schema)
    with test_schema.begin() as connection:
        connection.execute(text("ALTER TABLE user_profiles " + ddl))
    with test_schema.connect() as connection:
        before = inspect(connection).get_columns("user_profiles")
    with pytest.raises(RuntimeError, match=r"Schema User: user_profiles\."):
        with TestClient(main.app):
            pytest.fail("Service không được nhận request khi nâng cấp lỗi")
    with test_schema.connect() as connection:
        after = inspect(connection).get_columns("user_profiles")
    assert [(c["name"], str(c["type"]), c["nullable"], c["default"]) for c in after] == [
        (c["name"], str(c["type"]), c["nullable"], c["default"]) for c in before
    ]


def test_upgrade_rolls_back_first_column_when_second_ddl_fails(test_schema):
    legacy_schema(test_schema)

    def inject_error(connection, cursor, statement, parameters, context, executemany):
        if statement == database.PROFILE_DDL["address"]:
            # Gây lỗi PostgreSQL thực trong transaction sau khi cột ngày sinh đã được thêm.
            cursor.execute("SELECT 1 / 0")

    event.listen(test_schema, "before_cursor_execute", inject_error)
    try:
        with pytest.raises(DivisionByZero):
            database.initialize_database()
    finally:
        event.remove(test_schema, "before_cursor_execute", inject_error)

    with test_schema.connect() as connection:
        assert not {"date_of_birth", "address"} & {c["name"] for c in inspect(connection).get_columns("user_profiles")}
    database.initialize_database()
    audit_profile_schema(test_schema)


def test_two_startups_serialized(test_schema):
    legacy_schema(test_schema)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(database.initialize_database)
        second = pool.submit(database.initialize_database)
        first.result(timeout=15)
        second.result(timeout=15)
    audit_profile_schema(test_schema)
