# eu-gtm-engine — Agent Operating Guide

EU-compliant B2B GTM outbound engine: DNS/deliverability preflight, idempotent lead state ledger, German UWG §7 & regulated-claim guardrails, and pass^k golden-set hook evals.

## Stack & Environment
- **Language:** Python >= 3.11 (stdlib-only runtime; `dependencies = []`)
- **Test Runner:** `pytest>=8.0` (`pythonpath = ["src"]`, `testpaths = ["tests"]`)

## Executable Commands
- **Install Dev Deps:** `pip install -e ".[dev]"` (or `pip install pytest`)
- **Run Tests:** `pytest -v`
- **Single Test:** `pytest -v -k "<test_name>"`
- **Golden Eval Gate (`pass^3`):** `PYTHONPATH=src python -m eu_gtm_engine.cli --dataset datasets/golden_hooks_30.jsonl --k 3`

## Repository Map
- `src/eu_gtm_engine/dns_audit.py` — Secondary domain deliverability preflight (MX/SPF/DMARC/DKIM/age scoring).
- `src/eu_gtm_engine/guardrails.py` — Deterministic DACH UWG §7 routing & anti-slop/EU MDR claim gates.
- `src/eu_gtm_engine/ledger.py` — Idempotent SHA-256 lead state ledger (SQLite/Postgres compatible).
- `src/eu_gtm_engine/eval_harness.py` & `cli.py` — `pass^k` golden-set hook evaluation harness.
- `src/eu_gtm_engine/adapters/` — Integrations (`calcom.py`, `firecrawl.py`, `twenty_crm.py`, `webhook.py`).
- `datasets/golden_hooks_30.jsonl` — 30-case golden evaluation dataset.
- `tests/` — Unit & integration test suite.
- `specs/CONSTITUTION.md` — Non-negotiable engineering & domain invariants.
- `specs/TEMPLATE.md` — Spec-Driven Development template for non-trivial changes.
- `.beads/tasks.jsonl` — Git-backed task & dependency ledger for multi-session continuity.

## Working Agreements & Boundaries
### Always Do
- Keep runtime `dependencies = []` (Python >=3.11 stdlib only) unless explicitly approved.
- Never weaken DACH (`DE`, `AT`, `CH`) UWG §7 opt-in enforcement or EU MDR clinical-claim guardrails.
- Preserve deterministic `SHA-256(campaign_id + normalized_email)` idempotency in `ledger.py`.
- Every guardrail or generator change must pass the 30-case `pass^3` golden eval gate.
- Write or update unit tests in `tests/` for every behavioral change or bug fix.
- Log out-of-scope bugs or follow-up work in `.beads/tasks.jsonl` rather than expanding PR scope.

### Ask First
- Adding any new third-party dependency to `pyproject.toml`.
- Changing public module APIs, CLI flags, or SQL/ledger schemas.
- Modifying `.github/workflows/*.md` or `.lock.yml` permissions/safe-outputs.

### Never Do
- Never commit API keys, prospect PII, or real email lists.
- Never modify `datasets/golden_hooks_30.jsonl` just to make a failing test pass without explicit approval.
- Never add third-party runtime dependencies without approval.

## Definition of Done
Before opening or updating a PR, run and verify all checks pass:
1. `pytest -v`
2. `PYTHONPATH=src python -m eu_gtm_engine.cli --dataset datasets/golden_hooks_30.jsonl --k 3`
