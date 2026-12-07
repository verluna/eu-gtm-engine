## Summary
<!-- Concise description of what changed and why. -->

## Linked Issue / Spec / Bead
- Issue: #
- Spec: `specs/...` (if applicable)
- Bead ID: `bd-...` (if applicable)

## Verification (Pytest + 30-case pass^3 golden eval)
- [ ] `pytest -v` passes locally
- [ ] `PYTHONPATH=src python -m eu_gtm_engine.cli --dataset datasets/golden_hooks_30.jsonl --k 3` passes locally
- [ ] New/updated unit tests cover the change and edge cases
- [ ] Invariants in `specs/CONSTITUTION.md` and `AGENTS.md` preserved
- [ ] No secrets, PII, or unintended runtime dependencies added
