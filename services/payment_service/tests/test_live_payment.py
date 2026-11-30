"""C4/E2E qua Gateway. C5 mất phản hồi tại HTTP client của Payment, sau commit Loan thật."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import loan_client
from tests.smoke import API, audit, client, login, request_code, verify

pytestmark = pytest.mark.skipif(os.getenv("F168_PHASE4_ISOLATED") != "1", reason="Cần fixtures Phase 4 cô lập.")


@pytest.mark.parametrize("scenario", ["double", "two_keys", "conflict", "lost_response"])
def test_payment_http_and_postgres(scenario, monkeypatch):
    from tests.smtp_capture import mailbox

    number = ["double", "two_keys", "conflict", "lost_response"].index(scenario)
    email = f"f168-p4-{number}@example.com"
    with client() as http:
        auth = login(http, email)
        trace = os.environ["F168_TRACE_ID"] if number == 0 else str(uuid4())
        challenge = request_code(http, auth, trace)
        mail = mailbox(email)
        payload = verify(http, auth, challenge, mail.read_text())
        mail.unlink()
        headers = {**auth, "Idempotency-Key": str(uuid4())}
        path = API + "/payment-transactions"
        if scenario == "lost_response":
            real_post = httpx.post
            statuses = []

            def lose_after_commit(*args, **kwargs):
                response = real_post(*args, **kwargs)
                statuses.append(response.status_code)
                assert response.status_code in (200, 201)
                raise httpx.ReadTimeout("Test mất phản hồi sau commit")

            with monkeypatch.context() as local:
                local.setattr(loan_client.httpx, "post", lose_after_commit)
                with TestClient(app) as local_payment:
                    unknown = local_payment.post(path, headers=headers, json=payload)
            assert statuses == [201, 200] and unknown.status_code == 201
            pending = unknown.json()
            assert pending["status"] == "REQUIRES_RECONCILIATION" and pending["completed_at"] is None
            assert http.get(API + "/loans/" + pending["loan_id"], headers=auth).json()["outstanding_principal"] == 8_000_000
            subprocess.run([sys.executable, "reconcile.py", pending["id"]], check=True, capture_output=True)
            replay = http.post(path, headers=headers, json=payload)
            tx = replay.json()
            assert replay.status_code == 200 and pending["operation_id"] == tx["operation_id"]
            assert audit(http, auth, tx, 3) == ["UNKNOWN", "UNKNOWN", "SUCCESS"]
            return

        barrier = Barrier(2)
        def click(index):
            sent, body = dict(headers), dict(payload)
            if index == 1 and scenario == "two_keys":
                sent["Idempotency-Key"] = str(uuid4())
            if index == 1 and scenario == "conflict":
                body["payment_authorization"] = str(uuid4())
            barrier.wait(timeout=8)
            return http.post(path, headers=sent, json=body)

        with ThreadPoolExecutor(2) as pool:
            replies = list(pool.map(click, [0, 1]))
        statuses = sorted(r.status_code for r in replies)
        assert statuses == ([200, 201] if scenario == "double" else [201, 409])
        winner = next(r for r in replies if r.status_code == 201)
        tx = winner.json()
        headers["Idempotency-Key"] = winner.request.headers["Idempotency-Key"]
        if scenario == "double":
            assert replies[0].json()["id"] == replies[1].json()["id"]
        other_payload = {**payload, "payment_authorization": str(uuid4())}
        conflict = http.post(path, headers=headers, json=other_payload)
        assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "IDEMPOTENCY_KEY_CONFLICT"
        assert audit(http, auth, tx)
        other = login(http, "f168-p3-b@example.com")
        admin = login(http, "f168-p3-admin@example.com")
        assert http.get(path + "/" + tx["id"], headers=other).status_code == 404
        assert http.get(path, headers=other).json()["total"] == 0
        assert http.get(API + "/admin/payment-transactions", headers=auth).status_code == 403
        assert http.get(path + "/" + tx["id"], headers=admin).json() == tx
        assert http.post(path, headers=admin, json=payload).status_code == 403
        page = http.get(API + "/admin/payment-transactions?limit=1&offset=0", headers=admin).json()
        assert page["items"] == [tx] and page["limit"] == 1 and page["total"] >= 1
