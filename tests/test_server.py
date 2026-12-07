"""Live ephemeral-port HTTP integration tests for eu_gtm_engine.server."""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from typing import Iterator

import pytest

from eu_gtm_engine.server import create_server


@pytest.fixture()
def webhook_url() -> Iterator[str]:
    srv = create_server("127.0.0.1", 0, webhook_secret="test-secret-123456")
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=2)


def _post_json(url: str, body: bytes, secret: str | None = "test-secret-123456") -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if secret is not None:
        headers["X-Webhook-Secret"] = secret
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def test_health_endpoint_returns_ok_and_count(webhook_url: str) -> None:
    with urllib.request.urlopen(f"{webhook_url}/health", timeout=5) as resp:
        assert resp.status == 200
        data = json.loads(resp.read().decode("utf-8"))
        assert data["status"] == "ok"
        assert data["enrolled_leads"] == 0


def test_process_lead_enforces_auth_dach_uwg_and_idempotency(webhook_url: str) -> None:
    payload = json.dumps(
        {
            "campaign_id": "whx-2027",
            "email": "dr.weber@alpenspine.de",
            "first_name": "Elena",
            "last_name": "Weber",
            "company": "AlpenSpine",
            "domain": "alpenspine.de",
            "country": "DE",
            "evidence_facts": ["DKOU Berlin"],
        }
    ).encode("utf-8")

    # Wrong secret must be rejected with 401
    st_unauth, _ = _post_json(f"{webhook_url}/v1/leads/process", payload, secret="wrong")
    assert st_unauth == 401

    # Valid request succeeds and routes DACH lead to LinkedIn/Phone task
    st1, r1 = _post_json(f"{webhook_url}/v1/leads/process", payload)
    assert st1 == 200
    assert r1["accepted"] is True
    assert r1["duplicate"] is False
    assert r1["channel"] == "LINKEDIN_OR_PHONE_TASK"
    assert r1["twenty_bundle"]["task"] is not None

    # Duplicate retry returns duplicate=True and keeps ledger count at 1
    st2, r2 = _post_json(f"{webhook_url}/v1/leads/process", payload)
    assert st2 == 200
    assert r2["duplicate"] is True

    with urllib.request.urlopen(f"{webhook_url}/health", timeout=5) as resp:
        assert json.loads(resp.read().decode("utf-8"))["enrolled_leads"] == 1


def test_invalid_json_missing_fields_and_oversized_payload(webhook_url: str) -> None:
    st_bad, err_bad = _post_json(f"{webhook_url}/v1/leads/process", b"{not-json")
    assert st_bad == 400
    assert err_bad["error"] == "INVALID_JSON"

    st_missing, err_missing = _post_json(
        f"{webhook_url}/v1/leads/process",
        json.dumps({"email": "a@b.com"}).encode("utf-8"),
    )
    assert st_missing == 400
    assert err_missing["error"] == "MISSING_REQUIRED_FIELDS"

    huge = b"{" + b" " * 70_000 + b"}"
    st_big, _ = _post_json(f"{webhook_url}/v1/leads/process", huge)
    assert st_big == 413
