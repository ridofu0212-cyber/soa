"""Static/deep-link qua Gateway thật. Browser là gate riêng."""
import os
import re

import httpx
import pytest


@pytest.fixture(scope="module")
def gateway():
    with httpx.Client(base_url=os.getenv("F168_GATEWAY_URL", "http://127.0.0.1:8080"),
                      trust_env=False, timeout=12) as http:
        yield http


@pytest.mark.parametrize("route", [
    "/dang-nhap", "/xac-minh-email", "/goi-vay/example", "/khoan-vay/example",
    "/khoan-vay/thanh-toan/example", "/giao-dich/example", "/quan-tri?tab=don-vay",
])
def test_spa_deep_link_load_and_reload(gateway, route):
    for _ in range(2):
        response = gateway.get(route)
        assert response.status_code == 200 and 'id="root"' in response.text
        assert response.headers["Content-Type"].startswith("text/html")
        asset = re.search(r'src="(/assets/[^"]+\.js)"', response.text)
        assert asset and gateway.get(asset[1]).status_code == 200


def test_missing_asset_and_api_do_not_return_spa(gateway):
    for route in ("/assets/missing.js", "/api/v1/missing"):
        response = gateway.get(route)
        assert response.status_code == 404 and 'id="root"' not in response.text
    response = gateway.get("/api/v1/internal/installments/demo")
    assert response.status_code == 403 and response.json()["error"]["code"] == "INTERNAL_ROUTE_FORBIDDEN"


def test_demo_seed_through_public_apis(gateway):
    response = gateway.post("/api/v1/auth/login", data={
        "username": os.environ["DEMO_CUSTOMER_EMAIL"], "password": os.environ["DEMO_CUSTOMER_PASSWORD"],
    })
    assert response.status_code == 200
    headers = {"Authorization": "Bearer " + response.json()["access_token"]}
    products = gateway.get("/api/v1/loan-products").json()
    assert products["total"] == 2
    loans = gateway.get("/api/v1/loans", headers=headers).json()
    assert loans["total"] == 1
    loan = loans["items"][0]
    assert loan["principal_amount"] == loan["outstanding_principal"] == 12_000_000
    assert loan["term_months"] == 12 and float(loan["annual_interest_rate"]) == 0.12
    history = gateway.get(f"/api/v1/loans/{loan['id']}/installments", headers=headers).json()
    assert history["total"] == 12 and sum(row["principal_due"] for row in history["items"]) == 12_000_000
    assert sum(row["is_payable"] for row in history["items"]) >= 2
    apps = gateway.get("/api/v1/loan-applications", headers=headers).json()
    assert apps["total"] == 1 and apps["items"][0]["status"] == "APPROVED"
