# Architecture Best Practices & Reference Repositories — `eu-gtm-engine`

Prepared: 2026-12-07 (Live GitHub star counts verified via GitHub API)

---

## 1. Five Core Engineering Best Practices to Bake Into `eu-gtm-engine`

1. **Separate Regression Gates from Capability Evals (Anthropic Eval Standard)**
   - **Regression suite (100% blocking CI gate):** Must never break — `UWG § 7` DACH cold-email blocking, EU MDR / regulated-claim rejection, idempotent SQLite/Postgres writes, and young-domain warmup blocks.
   - **Capability suite (tracked over time):** 30-case golden dataset measuring personalization quality, factual grounding, and tone.
2. **Use `pass^k` (All `k` Succeed) — Not `pass@k` — for Automated Outbound**
   - `pass@k` fits human-in-the-loop coding where a developer can retry. Automated B2B outbound has real brand and legal blast radius, so `pass^3` (every trial succeeds consecutively) is the right reliability bar.
3. **Three-Tier Hybrid Grading + Transcript Audits**
   - Layer 1: **Deterministic code graders** (fast, €0: JSON schema, ≤18 words, banned-slop list, MDR claim regex, source-fact substring/citation check).
   - Layer 2: **LLM-as-judge** (only runs after Layer 1 passes; scores buyer relevance and natural tone on a fixed rubric).
   - Layer 3: **Human transcript inspection** (save failure transcripts as JSONL artifacts so you catch grader loopholes).
4. **Schema-First Structured Outputs & Cost-Per-1k Accounting**
   - Never silently swallow malformed LLM JSON (`try/except` fallback). Enforce strict Pydantic schemas with bounded validation retries (`instructor` / `pydantic-ai` pattern) and log `p50/p95 latency` + `USD per 1,000 leads` in every eval report.
5. **Grade Final Environment State, Not Just Generated Text**
   - Assert the actual database state (`lead_enrollments` row count, `idempotency_key`, routed channel, and suppression flag) under duplicate webhook retries — not just the LLM string.

---

## 2. Highest-Starred GitHub Repositories by Pillar (For Deep Investigation)

### Pillar A — LLM Evaluation Harnesses & Observability
| Repository | Stars | Language | What to Study / Steal |
|---|---:|---|---|
| [langfuse/langfuse](https://github.com/langfuse/langfuse) | 38,309 | TypeScript | Trace/dataset schema, cost-per-trace tracking, and human-annotation loops for calibrating LLM judges. |
| [mlflow/mlflow](https://github.com/mlflow/mlflow) | 29,118 | Python | Experiment run comparison tables and versioned prompt/artifact logging. |
| [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo) | 28,100 | TypeScript | **Best-in-class CI eval UX:** declarative YAML golden datasets, mixed deterministic + LLM assertions, red-teaming, and PR diff tables. |
| [comet-ml/opik](https://github.com/comet-ml/opik) | 23,578 | Java/Python | End-to-end agent trace evaluation and hallucination scoring patterns. |
| [confident-ai/deepeval](https://github.com/confident-ai/deepeval) | 19,944 | Python | **`pytest`-native LLM evals:** how to express faithfulness, relevancy, and custom G-Eval metrics as clean Python unit tests. |
| [openai/evals](https://github.com/openai/evals) | 19,849 | Python | Clean JSONL benchmark registry structure and separation of eval spec vs. completion function. |
| [vibrantlabsai/ragas](https://github.com/vibrantlabsai/ragas) | 16,560 | Python | Groundedness / faithfulness scoring patterns for checking whether claims match source context. |

### Pillar B — Guardrails, AI Gateways & Structured Outputs
| Repository | Stars | Language | What to Study / Steal |
|---|---:|---|---|
| [BerriAI/litellm](https://github.com/BerriAI/litellm) | 64,662 | Python | Unified multi-provider LLM client (Gemini/Claude/OpenAI) with built-in token-cost tables and fallback routing. |
| [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai) | 21,574 | Python | **Gold standard for typed Python agents:** strict Pydantic result validation, dependency injection for testability, and `pydantic-evals`. |
| [dottxt-ai/outlines](https://github.com/dottxt-ai/outlines) | 16,038 | Python | Constrained/structured generation guarantees for strict JSON output. |
| [567-labs/instructor](https://github.com/567-labs/instructor) | 14,173 | Python | **Cleanest validation-retry pattern:** automatically feeds Pydantic validation errors (e.g. `>18 words` or banned slop word) back to the LLM to self-correct. |
| [Portkey-AI/gateway](https://github.com/Portkey-AI/gateway) | 13,486 | TypeScript | Guardrail middleware architecture and budget caps across model providers. |
| [guardrails-ai/guardrails](https://github.com/guardrails-ai/guardrails) | 7,672 | Python | Composable input/output validator interface (`Validator` hub pattern). |
| [NVIDIA-NeMo/Guardrails](https://github.com/NVIDIA-NeMo/Guardrails) | 7,656 | Python | Programmable topical/policy rails (preventing off-policy claims in regulated verticals). |

### Pillar C — Email Deliverability, DNS (`SPF`/`DKIM`/`DMARC`) & Verification
| Repository | Stars | Language | What to Study / Steal |
|---|---:|---|---|
| [mail-in-a-box/mailinabox](https://github.com/mail-in-a-box/mailinabox) | 15,490 | Python | Reference DNS/mail-server health checks (`SPF`, `DKIM`, `DMARC`, `PTR`, TLS). |
| [reacherhq/check-if-email-exists](https://github.com/reacherhq/check-if-email-exists) | 10,596 | Rust | **Top open-source email verifier:** syntax, MX, disposable-domain, catch-all, and SMTP reachability taxonomy (mirrors MillionVerifier states). |
| [AfterShip/email-verifier](https://github.com/AfterShip/email-verifier) | 1,668 | Go | Clean disposable-domain + role-account (`info@`, `sales@`) + gravatar/MX verification logic. |
| [JoshData/python-email-validator](https://github.com/JoshData/python-email-validator) | 1,464 | Python | **Best Python syntax + DNS MX/deliverability validator** to use directly inside `eu-gtm-engine`. |
| [nicanorflavier/spf-dkim-dmarc-simplified](https://github.com/nicanorflavier/spf-dkim-dmarc-simplified) | 1,243 | Docs | Concise DNS authentication edge-case checklist (SPF 10-lookup limit, DMARC `p=reject` vs `p=none`). |
| [MattKeeley/Spoofy](https://github.com/MattKeeley/Spoofy) | 786 | Python | Clean Python SPF/DMARC policy parser (checking `~all` vs `-all`, `pct=`, `sp=`). |

### Pillar D — GTM Outbound, Open CRM & Durable Workflows
| Repository | Stars | Language | What to Study / Steal |
|---|---:|---|---|
| [firecrawl/firecrawl](https://github.com/firecrawl/firecrawl) | 217,805 | TypeScript | Clean web-to-Markdown company research ingestion (also powers Project 2 `gtm-leak-teardown`). |
| [n8n-io/n8n](https://github.com/n8n-io/n8n) | 213,361 | TypeScript | Webhook/workflow orchestration layer that calls `eu-gtm-engine` as a clean HTTP/CLI backend. |
| [twentyhq/twenty](https://github.com/twentyhq/twenty) | 61,972 | TypeScript | Modern open-source CRM data model (`Company`, `Person`, `Opportunity`, `Task`) for clean webhook payloads. |
| [temporalio/temporal](https://github.com/temporalio/temporal) | 24,919 | Go | Durable execution, retries, and idempotent workflow state guarantees. |
| [triggerdotdev/trigger.dev](https://github.com/triggerdotdev/trigger.dev) | 16,910 | TypeScript | Long-running AI job orchestration with built-in retries and observability. |
| [ethanplusai/sellbird](https://github.com/ethanplusai/sellbird) | 8,854 | Python | **Direct peer to inspect:** open-source Python AI outreach platform — inspect what it gets right AND where it lacks EU `UWG § 7` compliance, `pass^k` evals, and idempotent ledgers (your exact differentiation). |

---

## 3. Recommended Top 4 Repos to Inspect Deeply Before PR #1
1. **`promptfoo/promptfoo`** — steal their golden dataset schema + PR markdown results table.
2. **`567-labs/instructor` (or `pydantic/pydantic-ai`)** — steal the typed Pydantic output + automatic validation-retry loop.
3. **`ethanplusai/sellbird`** — direct open-source Python outreach peer; benchmark against it so `eu-gtm-engine` clearly wins on EU compliance, eval discipline, and reliability.
4. **`JoshData/python-email-validator` + `MattKeeley/Spoofy`** — steal SPF 10-lookup limit checking, DMARC enforcement policy parsing, and disposable/role-email hygiene.
