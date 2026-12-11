"""Black-box Gateway. Chạy sau khi Gateway và ba DB đã sẵn sàng."""
import os
from uuid import uuid4

import httpx
import pytest


@pytest.fixture(scope="module")
def client():
    base = os.getenv("F168_GATEWAY_URL", "http://127.0.0.1:8080")
    with httpx.Client(base_url=base, trust_env=False, timeout=10) as http:
        yield http


@pytest.mark.parametrize("name", ["user", "loan", "payment"])
def test_health_swagger_and_openapi(client, name):
    health = client.get("/health/" + name)
    assert health.status_code == 200
    assert health.json() == {"service": name, "status": "ok", "database": "ok"}
    docs = client.get("/docs/" + name)
    assert docs.status_code == 200 and "/openapi/" + name + ".json" in docs.text
    schema = client.get("/openapi/" + name + ".json").json()
    assert schema["info"]["title"] == f"F168 {name.capitalize()} Service"
    if name == "user":
        expected_paths = {
            "/health/user": {"get"},
            "/api/v1/auth/register": {"post"},
            "/api/v1/auth/verify-email": {"post"},
            "/api/v1/auth/resend-verification": {"post"},
            "/api/v1/auth/login": {"post"},
            "/api/v1/users/me": {"get", "patch"},
            "/api/v1/internal/users/{user_id}/verification": {"get"},
            "/api/v1/internal/users/{user_id}/verified-email": {"get"},
        }
        assert {path: set(methods) for path, methods in schema["paths"].items()} == expected_paths
        schemes = schema["components"]["securitySchemes"]
        assert schemes["OAuth2PasswordBearer"]["flows"]["password"]["tokenUrl"] == "/api/v1/auth/login"
        assert schemes["APIKeyHeader"]["name"] == "X-Internal-Token"
    elif name == "loan":
        expected_paths = {
            "/health/loan": {"get"},
            "/api/v1/loan-products": {"get"},
            "/api/v1/loan-products/{product_id}": {"get"},
            "/api/v1/loan-products/{product_id}/preview": {"post"},
            "/api/v1/loan-applications": {"get", "post"},
            "/api/v1/loan-applications/{application_id}": {"get"},
            "/api/v1/loans": {"get"},
            "/api/v1/loans/{loan_id}": {"get"},
            "/api/v1/loans/{loan_id}/installments": {"get"},
            "/api/v1/installments/{installment_id}": {"get"},
            "/api/v1/admin/loan-products": {"get", "post"},
            "/api/v1/admin/loan-products/{product_id}": {"patch"},
            "/api/v1/admin/loan-applications": {"get"},
            "/api/v1/admin/loans": {"get"},
            "/api/v1/internal/installments/{installment_id}": {"get"},
            "/api/v1/internal/installments/{installment_id}/settlements": {"post"},
        }
        assert {path: set(methods) for path, methods in schema["paths"].items()} == expected_paths
    else:
        expected = {"/health/payment": {"get"}, "/api/v1/payment-otp-requests": {"post"},
                    "/api/v1/payment-otp-verifications": {"post"}, "/api/v1/payment-transactions": {"get", "post"},
                    "/api/v1/payment-transactions/{transaction_id}": {"get"}, "/api/v1/admin/payment-transactions": {"get"}}
        assert {p: set(methods) for p, methods in schema["paths"].items()} == expected
        for path in expected:
            if path.startswith("/api"):
                assert all(op["security"] == [{"OAuth2PasswordBearer": []}] for op in schema["paths"][path].values())


@pytest.mark.parametrize("name,path", [
    ("payment", "payment-otp-requests"), ("payment", "payment-otp-verifications"),
    ("payment", "payment-transactions"), ("payment", "admin/payment-transactions"),
])
def test_reserved_resource_reaches_owner(client, name, path):
    request_id = str(uuid4())
    method = "POST" if "otp-" in path else "GET"
    response = client.request(method, "/api/v1/" + path, headers={"X-Request-ID": request_id})
    assert response.status_code == 401
    assert response.headers["X-Service-Name"] == name
    assert response.headers["X-Request-ID"] == request_id
    assert response.json()["error"]["code"] == "INVALID_TOKEN"
    assert response.json()["error"]["request_id"] == request_id


@pytest.mark.parametrize("method,path,body,status,code", [
    ("POST", "auth/login", {"data": {"username": "invalid-email", "password": "example-only"}},
     401, "INVALID_CREDENTIALS"),
    ("GET", "users/me", {}, 401, "INVALID_TOKEN"),
    ("PATCH", "users/me", {"json": {"full_name": "F168"}}, 401, "INVALID_TOKEN"),
    ("POST", "auth/register", {"json": {}}, 422, "VALIDATION_ERROR"),
    ("POST", "auth/verify-email", {"json": {}}, 422, "VALIDATION_ERROR"),
    ("POST", "auth/resend-verification", {"json": {}}, 422, "VALIDATION_ERROR"),
])
def test_user_routes_reach_phase2_handler(client, method, path, body, status, code):
    request_id = str(uuid4())
    response = client.request(method, "/api/v1/" + path, headers={"X-Request-ID": request_id}, **body)
    assert response.status_code == status
    assert response.headers["X-Service-Name"] == "user"
    assert response.headers["X-Request-ID"] == request_id
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["request_id"] == request_id


@pytest.mark.parametrize("method,path,status,code", [
    ("GET", "loan-products", 200, None),
    ("GET", "loan-applications", 401, "INVALID_TOKEN"),
    ("POST", "loan-applications", 401, "INVALID_TOKEN"),
    ("GET", "loans", 401, "INVALID_TOKEN"),
    ("GET", "installments/sample", 401, "INVALID_TOKEN"),
    ("GET", "admin/loan-products", 401, "INVALID_TOKEN"),
    ("POST", "admin/loan-products", 401, "INVALID_TOKEN"),
    ("GET", "admin/loan-applications", 401, "INVALID_TOKEN"),
    ("GET", "admin/loans", 401, "INVALID_TOKEN"),
])
def test_loan_routes_reach_phase3_handler(client, method, path, status, code):
    request_id = str(uuid4())
    response = client.request(method, "/api/v1/" + path, headers={"X-Request-ID": request_id})
    assert response.status_code == status
    assert response.headers["X-Service-Name"] == "loan"
    assert response.headers["X-Request-ID"] == request_id
    if code is None:
        assert set(response.json()) == {"items", "total", "limit", "offset"}
    else:
        assert response.json()["error"]["code"] == code
        assert response.json()["error"]["request_id"] == request_id


@pytest.mark.parametrize("path", [
    "/api/v1/internal", "/api/v1/internal/", "/api/v1/internal/users/demo/verification",
    "/api/v1/internal/installments/demo/settlements", "/api/v1/internal/users/demo/verified-email",
])
@pytest.mark.parametrize("method", ["GET", "POST"])
def test_gateway_blocks_internal(client, path, method):
    response = client.request(method, path, headers={"X-Internal-Token": "test-marker"})
    assert response.status_code == 403
    assert "X-Service-Name" not in response.headers
    error = response.json()["error"]
    assert error["code"] == "INTERNAL_ROUTE_FORBIDDEN"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_unknown_api_is_json(client):
    response = client.get("/api/v1/missing", headers={"X-Request-ID": "invalid-value"})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ROUTE_NOT_FOUND"
    assert response.headers["X-Request-ID"] != "invalid-value"


def test_gateway_serves_build_and_swagger_assets(client):
    assert client.get("/health/gateway").json() == {"service": "gateway", "status": "ok"}
    response = client.get("/")
    assert response.status_code == 200 and 'id="root"' in response.text
    for path in ["/swagger-assets/swagger-ui.css", "/swagger-assets/swagger-ui-bundle.js"]:
        asset = client.get(path)
        assert asset.status_code == 200 and len(asset.content) > 1000
