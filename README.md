# eu-gtm-engine

EU-compliant B2B outbound infrastructure in Python. Built for regulated European go-to-market teams (MedTech, Fintech, Enterprise SaaS) where naive US cold-email playbooks break deliverability, double-enroll prospects, or violate German competition law (**UWG § 7**).

## Core Architecture

1. **Secondary Domain Deliverability Preflight (`eu_gtm_engine.dns_audit`)**
   Scores sending domains (`0–100`) across `MX`, `SPF`, `DMARC`, `DKIM` selectors, domain registration age (`<21` day warmup block), and clean redirect resolution before a single mailbox goes live.
2. **Deterministic EU Legal & Claim Guardrails (`eu_gtm_engine.guardrails`)**
   - **DACH `UWG § 7` Router:** Automatically blocks cold email to `DE`, `AT`, and `CH` unless explicit opt-in is recorded, routing DACH prospects to `LINKEDIN_OR_PHONE_TASK`.
   - **Anti-Slop & Regulated Claim Gate:** Rejects LLM personalization hooks that exceed 18 words, contain generic AI filler (`revolutionize`, `synergy`, `cutting-edge`, `delighted`), or make prohibited clinical/diagnostic claims (EU MDR compliance).
3. **Idempotent Lead State Ledger (`eu_gtm_engine.ledger`)**
   SQLite/PostgreSQL-compatible ingestion store keyed by deterministic `SHA-256(campaign_id + normalized_email)` so webhook retries and overlapping CSV imports never double-message a buyer.
4. **`pass^k` Golden-Set Evaluation Harness (`eu_gtm_engine.eval_harness`)**
   Evaluates candidate hook generators across `k` trials per golden test case (`pass^3` strict consistency) while tracking token cost per 1,000 leads.

## Quickstart

```bash
pip install pytest
pytest -v
PYTHONPATH=src python3 -m eu_gtm_engine.cli --dataset datasets/golden_hooks_30.jsonl --k 3
```

## HTTP Webhook Server (for `n8n` & `Temporal`, Stdlib-Only)

```bash
export EU_GTM_WEBHOOK_SECRET="change-me"
PYTHONPATH=src python3 -m eu_gtm_engine.server --host 127.0.0.1 --port 8080 --db eu_gtm_ledger.db
```

Call `POST /v1/leads/process` from an `n8n` HTTP Request node with header `X-Webhook-Secret` and JSON body `{campaign_id, email, first_name, last_name, company, domain, country, evidence_facts}`. Check readiness at `GET /health`.
