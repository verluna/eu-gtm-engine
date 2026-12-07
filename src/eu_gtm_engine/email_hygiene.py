"""Email syntax, disposable-domain, and role-account hygiene validator."""
from __future__ import annotations

import re
from dataclasses import dataclass

EMAIL_RE = re.compile(r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$")

DISPOSABLE_DOMAINS: frozenset[str] = frozenset(
    {
        "mailinator.com",
        "tempmail.com",
        "10minutemail.com",
        "guerrillamail.com",
        "yopmail.com",
        "throwaway.email",
        "trashmail.com",
        "sharklasers.com",
    }
)

ROLE_PREFIXES: frozenset[str] = frozenset(
    {
        "info",
        "sales",
        "support",
        "admin",
        "contact",
        "hello",
        "noreply",
        "no-reply",
        "billing",
        "office",
        "marketing",
        "careers",
        "hr",
    }
)


@dataclass(frozen=True)
class EmailHygieneResult:
    email: str
    status: str  # SAFE | RISKY_ROLE | BLOCKED_DISPOSABLE | INVALID_SYNTAX
    allowed_for_outbound: bool
    reason: str


def check_email_hygiene(email: str, *, allow_role_accounts: bool = False) -> EmailHygieneResult:
    cleaned = (email or "").strip().lower()
    if not EMAIL_RE.match(cleaned):
        return EmailHygieneResult(
            email=cleaned,
            status="INVALID_SYNTAX",
            allowed_for_outbound=False,
            reason="FAILED_RFC_SYNTAX_CHECK",
        )

    local, domain = cleaned.rsplit("@", 1)
    if domain in DISPOSABLE_DOMAINS:
        return EmailHygieneResult(
            email=cleaned,
            status="BLOCKED_DISPOSABLE",
            allowed_for_outbound=False,
            reason=f"DISPOSABLE_DOMAIN:{domain}",
        )

    base_local = local.split("+", 1)[0]
    if base_local in ROLE_PREFIXES:
        return EmailHygieneResult(
            email=cleaned,
            status="RISKY_ROLE",
            allowed_for_outbound=allow_role_accounts,
            reason=f"ROLE_ACCOUNT:{base_local}",
        )

    return EmailHygieneResult(
        email=cleaned,
        status="SAFE",
        allowed_for_outbound=True,
        reason="SYNTAX_AND_HYGIENE_OK",
    )
