"""Stdlib-only HTTP webhook server exposing POST /v1/leads/process for n8n and Temporal."""
from __future__ import annotations

import argparse
import hmac
import json
import os
import threading
import urllib.error
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from eu_gtm_engine import __version__
from eu_gtm_engine.adapters.webhook import LeadEventPayload, process_lead_event
from eu_gtm_engine.generator import GeminiFlashProvider, LLMProvider, MockDeterministicProvider
from eu_gtm_engine.ledger import LeadLedger

MAX_BODY_BYTES = 65_536
REQUIRED_LEAD_FIELDS = ("campaign_id", "email", "company", "country")


class GTMWebhookServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        ledger: LeadLedger,
        provider: LLMProvider,
        webhook_secret: str | None = None,
    ) -> None:
        self.ledger = ledger
        self.provider = provider
        self.webhook_secret = webhook_secret or ""
        self.ledger_lock = threading.Lock()
        super().__init__(server_address, LeadWebhookHandler)


class LeadWebhookHandler(BaseHTTPRequestHandler):
    server: GTMWebhookServer

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress default noisy stderr logging during test runs; override via env if desired
        if os.environ.get("EU_GTM_VERBOSE_HTTP") == "1":
            super().log_message(format, *args)

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _check_auth(self) -> bool:
        expected = self.server.webhook_secret
        if not expected:
            return True
        provided = self.headers.get("X-Webhook-Secret", "")
        return hmac.compare_digest(expected, provided)

    def do_GET(self) -> None:
        if self.path == "/health":
            with self.server.ledger_lock:
                count = self.server.ledger.count()
            self._send_json(
                200,
                {"status": "ok", "version": __version__, "enrolled_leads": count},
            )
            return
        self._send_json(404, {"error": "NOT_FOUND"})

    def do_POST(self) -> None:
        if self.path != "/v1/leads/process":
            self._send_json(404, {"error": "NOT_FOUND"})
            return

        if not self._check_auth():
            self._send_json(401, {"error": "UNAUTHORIZED"})
            return

        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            self._send_json(400, {"error": "MISSING_CONTENT_LENGTH"})
            return
        try:
            content_length = int(raw_len)
        except ValueError:
            self._send_json(400, {"error": "INVALID_CONTENT_LENGTH"})
            return
        if content_length < 0 or content_length > MAX_BODY_BYTES:
            self._send_json(413, {"error": f"PAYLOAD_TOO_LARGE_MAX_{MAX_BODY_BYTES}"})
            return

        raw_body = self.rfile.read(content_length)
        try:
            data = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "INVALID_JSON"})
            return

        if not isinstance(data, dict):
            self._send_json(400, {"error": "JSON_OBJECT_REQUIRED"})
            return

        missing = [f for f in REQUIRED_LEAD_FIELDS if not str(data.get(f, "")).strip()]
        if missing:
            self._send_json(400, {"error": "MISSING_REQUIRED_FIELDS", "fields": missing})
            return

        raw_facts = data.get("evidence_facts", [])
        if not isinstance(raw_facts, list) or not all(isinstance(x, str) for x in raw_facts):
            self._send_json(400, {"error": "EVIDENCE_FACTS_MUST_BE_STRING_LIST"})
            return

        event = LeadEventPayload(
            campaign_id=str(data["campaign_id"]),
            email=str(data["email"]),
            first_name=str(data.get("first_name", "")),
            last_name=str(data.get("last_name", "")),
            company=str(data["company"]),
            domain=str(data.get("domain", "")),
            country=str(data["country"]),
            evidence_facts=tuple(raw_facts),
            explicit_opt_in=bool(data.get("explicit_opt_in", False)),
            calcom_url=str(data.get("calcom_url", "https://cal.com/verluna/15min")),
        )

        try:
            with self.server.ledger_lock:
                result = process_lead_event(
                    event,
                    ledger=self.server.ledger,
                    provider=self.server.provider,
                )
        except urllib.error.HTTPError as exc:
            self._send_json(502, {"error": "PROVIDER_HTTP_ERROR", "status": exc.code, "reason": str(exc.reason)})
            return
        except urllib.error.URLError as exc:
            self._send_json(502, {"error": "PROVIDER_NETWORK_ERROR", "reason": str(exc.reason)})
            return

        self._send_json(200, asdict(result))


def create_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    *,
    db_path: str = ":memory:",
    provider: LLMProvider | None = None,
    webhook_secret: str | None = None,
) -> GTMWebhookServer:
    ledger = LeadLedger(db_path=db_path)
    active_provider = provider or MockDeterministicProvider()
    return GTMWebhookServer(
        (host, port),
        ledger=ledger,
        provider=active_provider,
        webhook_secret=webhook_secret,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run eu-gtm-engine stdlib HTTP webhook server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--db", default="eu_gtm_ledger.db")
    parser.add_argument("--provider", choices=("mock", "gemini"), default="mock")
    args = parser.parse_args()

    provider: LLMProvider = MockDeterministicProvider() if args.provider == "mock" else GeminiFlashProvider()
    secret = os.environ.get("EU_GTM_WEBHOOK_SECRET", "")
    srv = create_server(args.host, args.port, db_path=args.db, provider=provider, webhook_secret=secret)
    print(f"eu-gtm-engine webhook server listening on http://{args.host}:{args.port} (provider={provider.name})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
