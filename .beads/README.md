# `.beads/` — Git-Backed Agent Task Graph

Lightweight, git-tracked task and dependency ledger inspired by [`steveyegge/beads`](https://github.com/steveyegge/beads).

## Why
Prevents context drift across multi-session coding agent runs. When an agent plans work or spots an out-of-scope bug mid-task, it appends a structured JSONL record to `.beads/tasks.jsonl` instead of bloating chat context or leaving orphan TODOs.

## Schema (`.beads/tasks.jsonl`)
One JSON object per line:
```json
{"id": "bd-001", "title": "Short imperative task", "status": "open", "priority": 2, "depends_on": [], "spec": "specs/001-example.md", "notes": "Context or reproduction details"}
```
- `status`: `open` | `in_progress` | `blocked` | `done`
- `priority`: `0` (critical) to `3` (backlog)
