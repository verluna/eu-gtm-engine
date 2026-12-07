"""Stateless, idempotent n8n webhook and Temporal-activity-safe lead pipeline handler."""
from __future__ import annotations

from dataclasses import dataclass

from eu_gtm_engine.adapters.calcom import build_calcom_booking_url
from eu_gtm_engine.adapters.twenty_crm import TwentySyncBundle, build_twenty_crm_bundle
from eu_gtm_engine.email_hygiene import check_email_hygiene
from eu_gtm_engine.eval_harness import GoldenCase
from eu_gtm_engine.generator import LLMProvider, generate_validated_hook
from eu_gtm_engine.guardrails import route_lead_by_jurisdiction
from eu_gtm_engine.ledger import LeadLedger


@dataclass(frozen=True)
class LeadEventPayload:
    campaign_id: str
    email: str
    first_name: str
    last_name: str
    company: str
    domain: str
    country: str
    evidence_facts: tuple[str, ...]
    explicit_opt_in: bool = False
    calcom_url: str = "https://cal.com/verluna/15min"


@dataclass(frozen=True)
class LeadProcessResult:
    accepted: bool
    duplicate: bool
    idempotency_key: str | None
    channel: str
    reason: str
    hook: str | None
    booking_url: str | None
    twenty_bundle: TwentySyncBundle | None


def process_lead_event(
    event: LeadEventPayload,
    *,
    ledger: LeadLedger,
    provider: LLMProvider,
) -> LeadProcessResult:
    hygiene = check_email_hygiene(event.email)
    if not hygiene.allowed_for_outbound:
        return LeadProcessResult(
            accepted=False,
            duplicate=False,
            idempotency_key=None,
            channel="REJECTED",
            reason=hygiene.reason,
            hook=None,
            booking_url=None,
            twenty_bundle=None,
        )

    route = route_lead_by_jurisdiction(event.country, explicit_opt_in=event.explicit_opt_in)
    case = GoldenCase(
        case_id=f"{event.campaign_id}:{event.email}",
        company=event.company,
        country=event.country,
        evidence_facts=event.evidence_facts,
    )
    gen = generate_validated_hook(case, provider, max_retries=2)
    if not gen.passed:
        return LeadProcessResult(
            accepted=False,
            duplicate=False,
            idempotency_key=None,
            channel="GUARDRAIL_FAILED",
            reason=";".join(gen.final_violations),
            hook=gen.hook,
            booking_url=None,
            twenty_bundle=None,
        )

    receipt = ledger.record_enrollment(
        campaign_id=event.campaign_id,
        email=event.email,
        country=event.country,
        channel=route.channel,
        hook=gen.hook,
    )
    if not receipt.inserted:
        return LeadProcessResult(
            accepted=True,
            duplicate=True,
            idempotency_key=receipt.idempotency_key,
            channel=receipt.channel,
            reason="IDEMPOTENT_DUPLICATE_SKIPPED",
            hook=gen.hook,
            booking_url=None,
            twenty_bundle=None,
        )

    booking_url = build_calcom_booking_url(
        event.calcom_url,
        campaign_id=event.campaign_id,
        company=event.company,
        channel=route.channel,
    )
    twenty = build_twenty_crm_bundle(
        company_name=event.company,
        domain=event.domain,
        email=event.email,
        first_name=event.first_name,
        last_name=event.last_name,
        country=event.country,
        channel=route.channel,
        hook=gen.hook,
        campaign_id=event.campaign_id,
    )

    return LeadProcessResult(
        accepted=True,
        duplicate=False,
        idempotency_key=receipt.idempotency_key,
        channel=route.channel,
        reason=route.reason,
        hook=gen.hook,
        booking_url=booking_url,
        twenty_bundle=twenty,
    )
