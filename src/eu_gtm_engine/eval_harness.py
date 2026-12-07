"""pass^k golden-set evaluation harness and unit-cost calculator for outbound hooks."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from eu_gtm_engine.guardrails import validate_outreach_hook


@dataclass(frozen=True)
class GoldenCase:
    case_id: str
    company: str
    country: str
    evidence_facts: tuple[str, ...]
    max_words: int = 18


@dataclass(frozen=True)
class EvalSummary:
    total_cases: int
    k: int
    pass_at_k_cases: int
    pass_hat_k_rate: float
    estimated_cost_per_1k_leads_usd: float


HookGenerator = Callable[[GoldenCase, int], tuple[str, int, int]]


def evaluate_pass_hat_k(
    cases: list[GoldenCase],
    generator: HookGenerator,
    *,
    k: int = 3,
    input_price_per_1m: float = 0.15,
    output_price_per_1m: float = 0.60,
) -> EvalSummary:
    if not cases or k < 1:
        raise ValueError("cases must be non-empty and k >= 1")

    strict_passes = 0
    total_in_tokens = 0
    total_out_tokens = 0
    total_runs = 0

    for case in cases:
        trial_passes = 0
        for trial_idx in range(k):
            hook, in_tok, out_tok = generator(case, trial_idx)
            total_in_tokens += in_tok
            total_out_tokens += out_tok
            total_runs += 1
            res = validate_outreach_hook(
                hook,
                max_words=case.max_words,
                allowed_facts=case.evidence_facts,
            )
            if res.passed:
                trial_passes += 1
        if trial_passes == k:
            strict_passes += 1

    avg_in = total_in_tokens / total_runs
    avg_out = total_out_tokens / total_runs
    cost_per_call = (avg_in / 1_000_000) * input_price_per_1m + (avg_out / 1_000_000) * output_price_per_1m
    cost_per_1k = round(cost_per_call * 1000, 4)

    return EvalSummary(
        total_cases=len(cases),
        k=k,
        pass_at_k_cases=strict_passes,
        pass_hat_k_rate=round(strict_passes / len(cases), 4),
        estimated_cost_per_1k_leads_usd=cost_per_1k,
    )
