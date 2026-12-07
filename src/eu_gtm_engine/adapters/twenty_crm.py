"""Twenty CRM payload mapper for Company, Person, and UWG-compliant Task objects."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TwentySyncBundle:
    company: dict[str, object]
    person: dict[str, object]
    task: dict[str, object] | None


def build_twenty_crm_bundle(
    *,
    company_name: str,
    domain: str,
    email: str,
    first_name: str,
    last_name: str,
    country: str,
    channel: str,
    hook: str,
    campaign_id: str,
) -> TwentySyncBundle:
    company = {
        "name": company_name.strip(),
        "domainName": {"primaryLinkUrl": f"https://{domain.strip().lower()}"} if domain else None,
        "address": {"addressCountry": country.strip().upper()},
    }
    person = {
        "name": {"firstName": first_name.strip(), "lastName": last_name.strip()},
        "emails": {"primaryEmail": email.strip().lower()},
    }

    task: dict[str, object] | None = None
    if channel == "LINKEDIN_OR_PHONE_TASK":
        task = {
            "title": f"[DACH UWG §7] LinkedIn/Phone outreach: {company_name} ({first_name} {last_name})".strip(),
            "status": "TODO",
            "body": f"Campaign: {campaign_id}\nChannel: LinkedIn/Phone ONLY (cold email blocked by UWG §7)\nHook: {hook}",
        }

    return TwentySyncBundle(company=company, person=person, task=task)
