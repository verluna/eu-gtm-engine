# Spec: Stdlib-Only HTTP Webhook Server (`POST /v1/leads/process`)

- **Status:** Implemented
- **Owner:** Tolga Oral (@MonetixPayne)
- **Bead ID:** `bd-002`

## 1. Intent (What & Why)
Allow `n8n` workflows and `Temporal` activities to invoke `eu-gtm-engine`'s full pipeline (email hygiene, DACH `UWG § 7` routing, validation-retry hook generation, idempotent ledger, Twenty CRM mapping, and Cal.com link injection) over HTTP without adding any third-party runtime dependencies (`dependencies = []`).

## 2. Non-Goals (Out of Scope)
- No FastAPI/Uvicorn dependency (stdlib `http.server.ThreadingHTTPServer` only).
- No TLS termination (handled by reverse proxy such as Caddy/Nginx on Hetzner).
- No changes to `datasets/golden_hooks_30.jsonl` or `guardrails.py` invariants.

## 3. Technical Plan
- **Affected modules:**
  - New: `src/eu_gtm_engine/server.py` (`create_server`, `LeadWebhookHandler`, CLI entrypoint)
  - New: `tests/test_server.py` (live ephemeral-port HTTP integration tests)
  - Updated: `README.md` (server startup & `n8n` `curl` example), `.beads/tasks.jsonl`
- **Data / contract changes:**
  - `GET /health` -> `200 {"status": "ok", "version": "...", "enrolled_leads": int}`
  - `POST /v1/leads/process` -> `200` with serialized `LeadProcessResult` (`400` bad input, `401` invalid `X-Webhook-Secret`, `413` body > 64 KB).
- **Security & compliance invariants checked:**
  - Constant-time `hmac.compare_digest` verification when `webhook_secret` is configured.
  - Bounded `Content-Length` (`<= 65536` bytes).
  - Preserves DACH `UWG § 7` blocking, EU MDR claim guardrails, and `SHA-256` idempotency.

## 4. Granular Tasks
- [x] Implement `src/eu_gtm_engine/server.py` with thread-safe ledger locking
- [x] Add live HTTP integration tests in `tests/test_server.py`
- [x] Document startup & `curl`/`n8n` usage in `README.md`
- [x] Run `pytest -v` and 30-case `pass^3` golden eval gate

## 5. Verification
```bash
pytest -v
PYTHONPATH=src python3 -m eu_gtm_engine.cli --dataset datasets/golden_hooks_30.jsonl --k 3
```
