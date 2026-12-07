---
on:
  issues:
    types: [opened, reopened]

engine: gemini

permissions:
  contents: read
  issues: read

tools:
  github:
    toolsets: [context, repos, issues]

network: defaults

safe-outputs:
  threat-detection:
    engine: false
  add-labels:
    max: 4
  add-comment:
    max: 1
---

# Automated Issue Triage (eu-gtm-engine)

Triage newly opened issues so human engineers and coding agents can pick them up cleanly.

## Instructions
1. Read the issue title, body, `AGENTS.md`, and `specs/CONSTITUTION.md`.
2. Check existing open issues for potential duplicates.
3. Evaluate whether the issue has clear:
   - Goal & affected module(s)
   - Testable acceptance criteria
   - Exact verification command (e.g., `pytest -v`)
4. Apply up to 3 appropriate labels via `add-labels` (for example: `bug`, `enhancement`, `agent-ready`, `needs-info`, `documentation`, `ci`).
5. Post one concise triage comment via `add-comment`:
   - Flag any potential duplicate issue numbers.
   - If key details are missing, ask up to 3 crisp clarifying questions.
   - If well-scoped, confirm the likely affected files in `src/` and `tests/`.
