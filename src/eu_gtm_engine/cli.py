"""CLI eval runner producing promptfoo-style Markdown PR scorecards and failure JSONL transcripts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from eu_gtm_engine.eval_harness import GoldenCase
from eu_gtm_engine.generator import GeminiFlashProvider, LLMProvider, MockDeterministicProvider, generate_validated_hook
from eu_gtm_engine.guardrails import route_lead_by_jurisdiction


def load_golden_jsonl(path: Path) -> list[GoldenCase]:
    cases: list[GoldenCase] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        obj = json.loads(line)
        cases.append(
            GoldenCase(
                case_id=obj["case_id"],
                company=obj["company"],
                country=obj["country"],
                evidence_facts=tuple(obj["evidence_facts"]),
                max_words=int(obj.get("max_words", 18)),
            )
        )
    return cases


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 3)


def run_eval_suite(
    cases: list[GoldenCase],
    provider: LLMProvider,
    *,
    k: int = 3,
    max_retries: int = 2,
    input_price_per_1m: float = 0.15,
    output_price_per_1m: float = 0.60,
) -> tuple[str, list[dict[str, object]], float]:
    strict_passes = 0
    dach_blocked = 0
    latencies: list[float] = []
    total_in = 0
    total_out = 0
    failures: list[dict[str, object]] = []

    for case in cases:
        route = route_lead_by_jurisdiction(case.country, explicit_opt_in=False)
        if route.channel == "LINKEDIN_OR_PHONE_TASK":
            dach_blocked += 1

        trial_passes = 0
        for trial in range(k):
            res = generate_validated_hook(case, provider, max_retries=max_retries)
            latencies.append(res.total_latency_ms)
            total_in += res.total_input_tokens
            total_out += res.total_output_tokens
            if res.passed:
                trial_passes += 1
            else:
                failures.append(
                    {
                        "case_id": case.case_id,
                        "trial": trial,
                        "hook": res.hook,
                        "violations": list(res.final_violations),
                        "transcript": list(res.transcript),
                    }
                )
        if trial_passes == k:
            strict_passes += 1

    total_runs = len(cases) * k
    avg_in = total_in / total_runs
    avg_out = total_out / total_runs
    cost_1k = round(((avg_in / 1_000_000) * input_price_per_1m + (avg_out / 1_000_000) * output_price_per_1m) * 1000, 4)
    rate = round(strict_passes / len(cases), 4)

    md = "\n".join(
        [
            f"## eu-gtm-engine `pass^{k}` Evaluation Scorecard",
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| Provider | `{provider.name}` |",
            f"| Golden Cases | `{len(cases)}` (DACH UWG-routed: `{dach_blocked}`) |",
            f"| Strict `pass^{k}` Rate | **`{strict_passes}/{len(cases)} ({rate * 100:.1f}%)`** |",
            f"| p50 / p95 Latency | `{percentile(latencies, 50)} ms` / `{percentile(latencies, 95)} ms` |",
            f"| Est. Cost per 1,000 Leads | `${cost_1k}` |",
            f"| Failed Trials Logged | `{len(failures)}` |",
        ]
    )
    return md, failures, rate


def main() -> None:
    parser = argparse.ArgumentParser(description="Run pass^k golden-set evaluation for eu-gtm-engine.")
    parser.add_argument("--dataset", default="datasets/golden_hooks_30.jsonl")
    parser.add_argument("--provider", choices=("mock", "gemini"), default="mock")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--failures-out", default="")
    args = parser.parse_args()

    cases = load_golden_jsonl(Path(args.dataset))
    provider: LLMProvider = MockDeterministicProvider() if args.provider == "mock" else GeminiFlashProvider()
    md, failures, rate = run_eval_suite(cases, provider, k=args.k)
    print(md)
    if args.failures_out and failures:
        Path(args.failures_out).write_text("\n".join(json.dumps(f) for f in failures), encoding="utf-8")
    if rate < 1.0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
