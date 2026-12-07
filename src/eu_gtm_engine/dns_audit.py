"""Secondary domain DNS & deliverability preflight auditor with injectable resolvers."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

DKIM_SELECTORS: tuple[str, ...] = (
    "google",
    "selector1",
    "selector2",
    "default",
    "s1",
    "s2",
    "k1",
    "mail",
    "dkim",
    "zoho",
)

DnsResolver = Callable[[str, str], list[str]]


@dataclass(frozen=True)
class DomainAuditResult:
    domain: str
    score: int
    verdict: str
    age_days: int | None
    has_mx: bool
    has_spf: bool
    has_dmarc: bool
    dkim_selectors: tuple[str, ...]
    redirect_matches_target: bool
    issues: tuple[str, ...] = field(default_factory=tuple)


def normalize_domain(raw: str) -> str:
    cleaned = raw.strip().lower().replace("https://", "").replace("http://", "")
    return cleaned.split("/")[0]


def score_domain_health(
    domain: str,
    resolver: DnsResolver,
    *,
    age_days: int | None = None,
    redirect_final_url: str | None = None,
    expected_redirect_substring: str | None = None,
) -> DomainAuditResult:
    norm = normalize_domain(domain)
    mx = resolver(norm, "MX")
    txt = resolver(norm, "TXT")
    dmarc = [r for r in resolver(f"_dmarc.{norm}", "TXT") if "v=dmarc1" in r.lower()]
    spf = [r for r in txt if "v=spf1" in r.lower()]

    found_dkim: list[str] = []
    for sel in DKIM_SELECTORS:
        recs = resolver(f"{sel}._domainkey.{norm}", "TXT")
        joined = " ".join(recs)
        if "v=dkim1" in joined.lower() or "p=" in joined.lower():
            found_dkim.append(sel)

    score = 0
    issues: list[str] = []

    if mx:
        score += 20
    else:
        issues.append("MISSING_MX")

    if spf:
        score += 25
    else:
        issues.append("MISSING_SPF")

    if dmarc:
        score += 25
    else:
        issues.append("MISSING_DMARC")

    if found_dkim:
        score += 20
    else:
        issues.append("MISSING_DKIM")

    redirect_ok = False
    if expected_redirect_substring:
        if redirect_final_url and expected_redirect_substring.lower() in redirect_final_url.lower():
            redirect_ok = True
            score += 10
        else:
            issues.append("REDIRECT_MISMATCH")
    else:
        redirect_ok = True
        score += 10

    warmup_blocked = False
    if age_days is not None and age_days < 21:
        warmup_blocked = True
        issues.append(f"DOMAIN_TOO_NEW_{age_days}D")

    if score >= 90 and not warmup_blocked:
        verdict = "READY_TO_SEND"
    elif score >= 90 and warmup_blocked:
        verdict = "WARMUP_ONLY"
    elif score >= 45:
        verdict = "NEEDS_DNS_FIXES"
    else:
        verdict = "NOT_CONFIGURED"

    return DomainAuditResult(
        domain=norm,
        score=score,
        verdict=verdict,
        age_days=age_days,
        has_mx=bool(mx),
        has_spf=bool(spf),
        has_dmarc=bool(dmarc),
        dkim_selectors=tuple(found_dkim),
        redirect_matches_target=redirect_ok,
        issues=tuple(issues),
    )
