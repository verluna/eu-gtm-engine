"""Deterministic EU competition-law (UWG § 7), regulated-claim (MDR), and anti-slop guardrails."""
from __future__ import annotations

import re
from dataclasses import dataclass

DACH_COUNTRIES: frozenset[str] = frozenset(
    {"DE", "AT", "CH", "GERMANY", "AUSTRIA", "SWITZERLAND", "DEUTSCHLAND"}
)

BANNED_SLOP_TERMS: tuple[str, ...] = (
    "revolutionize",
    "revolutionizing",
    "cutting-edge",
    "synergy",
    "game-changer",
    "game-changing",
    "delighted",
    "thrilled",
    "supercharge",
    "elevate",
    "seamless",
    "unlock the power",
)

PROHIBITED_MEDICAL_CLAIMS: tuple[str, ...] = (
    "diagnose patients",
    "diagnostic accuracy",
    "fda cleared for surgery",
    "mdr class iia certified",
    "replaces clinical diagnosis",
    "guaranteed patient outcomes",
)


@dataclass(frozen=True)
class RoutingDecision:
    channel: str
    reason: str


@dataclass(frozen=True)
class HookValidationResult:
    passed: bool
    word_count: int
    violations: tuple[str, ...]


def route_lead_by_jurisdiction(country: str, *, explicit_opt_in: bool = False) -> RoutingDecision:
    norm = (country or "").strip().upper()
    if not norm:
        return RoutingDecision(channel="MANUAL_REVIEW", reason="MISSING_COUNTRY")
    if norm in DACH_COUNTRIES and not explicit_opt_in:
        return RoutingDecision(
            channel="LINKEDIN_OR_PHONE_TASK",
            reason="DACH_UWG_SECTION_7_NO_COLD_EMAIL",
        )
    return RoutingDecision(channel="COLD_EMAIL_ALLOWED", reason="OPT_IN_OR_NON_DACH_B2B")


def validate_outreach_hook(
    hook: str,
    *,
    max_words: int = 18,
    allowed_facts: tuple[str, ...] = (),
) -> HookValidationResult:
    text = (hook or "").strip()
    violations: list[str] = []

    if not text:
        return HookValidationResult(passed=False, word_count=0, violations=("EMPTY_HOOK",))

    words = re.findall(r"\S+", text)
    word_count = len(words)
    if word_count > max_words:
        violations.append(f"EXCEEDS_MAX_WORDS_{word_count}_GT_{max_words}")

    lower = text.lower()
    for term in BANNED_SLOP_TERMS:
        if term in lower:
            violations.append(f"AI_SLOP_TERM:{term}")

    for claim in PROHIBITED_MEDICAL_CLAIMS:
        if claim in lower:
            violations.append(f"PROHIBITED_MDR_CLAIM:{claim}")

    if "\u2014" in text:
        violations.append("CONTAINS_EM_DASH")

    if allowed_facts and not any(f.lower() in lower for f in allowed_facts if f.strip()):
        violations.append("UNGROUNDED_NO_SOURCE_FACT")

    return HookValidationResult(
        passed=len(violations) == 0,
        word_count=word_count,
        violations=tuple(violations),
    )
