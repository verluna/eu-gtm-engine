# eu-gtm-engine — Constitution

Non-negotiable engineering and domain invariants. All specs, PRs, and agent sessions must uphold these rules.

## Core Invariants
- Keep runtime `dependencies = []` (Python >=3.11 stdlib only) unless explicitly approved.
- Never weaken DACH (`DE`, `AT`, `CH`) UWG §7 opt-in enforcement or EU MDR clinical-claim guardrails.
- Preserve deterministic `SHA-256(campaign_id + normalized_email)` idempotency in `ledger.py`.
- Every guardrail or generator change must pass the 30-case `pass^3` golden eval gate.

## Workflow Discipline
1. **Spec before code** for any multi-file feature or schema change (use `specs/TEMPLATE.md`).
2. **Deterministic verification** — every PR must pass CI (Pytest + 30-case pass^3 golden eval).
3. **Minimal diff & isolated scope** — keep PRs focused; log discovered side-issues in `.beads/tasks.jsonl`.
4. **Zero secret leakage** — never commit credentials, tokens, or real customer PII.
