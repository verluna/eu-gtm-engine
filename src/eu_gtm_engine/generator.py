"""Typed hook generator with instructor-style validation-retry self-correction."""
from __future__ import annotations

import json
import os
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol

from eu_gtm_engine.eval_harness import GoldenCase
from eu_gtm_engine.guardrails import validate_outreach_hook


@dataclass(frozen=True)
class ProviderResponse:
    hook: str
    input_tokens: int
    output_tokens: int
    latency_ms: float


class LLMProvider(Protocol):
    name: str

    def generate(self, prompt: str, *, attempt: int, prior_violations: tuple[str, ...]) -> ProviderResponse: ...


@dataclass(frozen=True)
class ValidatedGenerationResult:
    case_id: str
    passed: bool
    hook: str
    attempts_used: int
    total_input_tokens: int
    total_output_tokens: int
    total_latency_ms: float
    final_violations: tuple[str, ...]
    transcript: tuple[dict[str, object], ...] = field(default_factory=tuple)


class MockDeterministicProvider:
    """Zero-cost deterministic provider for CI & validation-retry testing."""

    name = "mock-deterministic"

    def __init__(self, *, fail_first_attempt_for: frozenset[str] = frozenset()) -> None:
        self._fail_first = fail_first_attempt_for

    def generate(self, prompt: str, *, attempt: int, prior_violations: tuple[str, ...]) -> ProviderResponse:
        start = time.perf_counter()
        company = "Acme"
        fact = "Q1 event"
        case_id = ""
        for line in prompt.splitlines():
            if line.startswith("CASE_ID:"):
                case_id = line.split(":", 1)[1].strip()
            elif line.startswith("COMPANY:"):
                company = line.split(":", 1)[1].strip()
            elif line.startswith("EVIDENCE:"):
                raw_facts = [x.strip() for x in line.split(":", 1)[1].split("|") if x.strip()]
                if raw_facts:
                    fact = raw_facts[0]

        if attempt == 0 and case_id in self._fail_first:
            hook = f"We are thrilled to revolutionize {company} with cutting-edge synergy!"
        else:
            hook = f"Saw {company} listed for {fact}; happy to share a 60-second workflow preview."

        elapsed = (time.perf_counter() - start) * 1000.0
        return ProviderResponse(hook=hook, input_tokens=240, output_tokens=24, latency_ms=round(elapsed, 3))


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


class GeminiFlashProvider:
    """Live Google Gemini Flash provider using standard library urllib (reads GEMINI_API_KEY)."""

    name = DEFAULT_GEMINI_MODEL

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        if not self._api_key:
            raise ValueError("GEMINI_API_KEY is required for GeminiFlashProvider")
        self._model = model or os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
        self.name = self._model

    def generate(self, prompt: str, *, attempt: int, prior_violations: tuple[str, ...]) -> ProviderResponse:
        start = time.perf_counter()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._model}:generateContent?key={self._api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        usage = data.get("usageMetadata", {})
        elapsed = (time.perf_counter() - start) * 1000.0
        return ProviderResponse(
            hook=str(parsed.get("hook", "")).strip(),
            input_tokens=int(usage.get("promptTokenCount", 300)),
            output_tokens=int(usage.get("candidatesTokenCount", 35)),
            latency_ms=round(elapsed, 2),
        )


def build_hook_prompt(case: GoldenCase, prior_violations: tuple[str, ...] = ()) -> str:
    facts = " | ".join(case.evidence_facts)
    lines = [
        "Write ONE B2B outreach opening hook in strict JSON: {\"hook\": \"...\"}.",
        (
            f"Rules: <= {case.max_words} words, no AI buzzwords, no em-dashes, no medical diagnostic claims, "
            "cite at least one EVIDENCE fact verbatim. "
            "EVIDENCE describes the prospect only: never invent dates/timeframes (e.g. 'last month', 'recently'), "
            "never fabricate prior meetings or showcases, and never attribute the sender's product to the prospect."
        ),
        f"CASE_ID: {case.case_id}",
        f"COMPANY: {case.company}",
        f"COUNTRY: {case.country}",
        f"EVIDENCE: {facts}",
    ]
    if prior_violations:
        lines.append(f"PREVIOUS ATTEMPT FAILED VALIDATION: {', '.join(prior_violations)}. Fix every violation.")
    return "\n".join(lines)


def generate_validated_hook(
    case: GoldenCase,
    provider: LLMProvider,
    *,
    max_retries: int = 2,
) -> ValidatedGenerationResult:
    prior_violations: tuple[str, ...] = ()
    transcript: list[dict[str, object]] = []
    total_in = 0
    total_out = 0
    total_ms = 0.0
    last_hook = ""

    for attempt in range(max_retries + 1):
        prompt = build_hook_prompt(case, prior_violations=prior_violations)
        resp = provider.generate(prompt, attempt=attempt, prior_violations=prior_violations)
        total_in += resp.input_tokens
        total_out += resp.output_tokens
        total_ms += resp.latency_ms
        last_hook = resp.hook

        check = validate_outreach_hook(
            resp.hook,
            max_words=case.max_words,
            allowed_facts=case.evidence_facts,
        )
        transcript.append(
            {
                "attempt": attempt,
                "hook": resp.hook,
                "passed": check.passed,
                "violations": list(check.violations),
                "latency_ms": resp.latency_ms,
            }
        )
        if check.passed:
            return ValidatedGenerationResult(
                case_id=case.case_id,
                passed=True,
                hook=resp.hook,
                attempts_used=attempt + 1,
                total_input_tokens=total_in,
                total_output_tokens=total_out,
                total_latency_ms=round(total_ms, 3),
                final_violations=(),
                transcript=tuple(transcript),
            )
        prior_violations = check.violations

    return ValidatedGenerationResult(
        case_id=case.case_id,
        passed=False,
        hook=last_hook,
        attempts_used=max_retries + 1,
        total_input_tokens=total_in,
        total_output_tokens=total_out,
        total_latency_ms=round(total_ms, 3),
        final_violations=prior_violations,
        transcript=tuple(transcript),
    )
