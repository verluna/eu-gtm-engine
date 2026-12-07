"""PR #1 tests: SPF/DMARC policy, email hygiene, validation-retry generator, 30-case golden set, and adapters."""
from pathlib import Path

from eu_gtm_engine.adapters.firecrawl import extract_evidence_facts
from eu_gtm_engine.adapters.webhook import LeadEventPayload, process_lead_event
from eu_gtm_engine.cli import load_golden_jsonl, run_eval_suite
from eu_gtm_engine.dns_audit import count_spf_dns_lookups, score_domain_health
from eu_gtm_engine.email_hygiene import check_email_hygiene
from eu_gtm_engine.eval_harness import GoldenCase
from eu_gtm_engine.generator import MockDeterministicProvider, generate_validated_hook
from eu_gtm_engine.ledger import LeadLedger


def test_spf_10_lookup_limit_and_dmarc_p_none_penalties() -> None:
    many_includes = "v=spf1 " + " ".join(f"include:s{i}.example.com" for i in range(11)) + " ~all"
    assert count_spf_dns_lookups(many_includes) == 11

    records = {
        ("weak.de", "MX"): ["10 mx.google.com"],
        ("weak.de", "TXT"): [many_includes],
        ("_dmarc.weak.de", "TXT"): ["v=DMARC1; p=none;"],
        ("google._domainkey.weak.de", "TXT"): ["v=DKIM1; p=abc"],
    }
    res = score_domain_health("weak.de", lambda n, t: records.get((n, t), []), age_days=90)
    assert res.spf_lookup_count == 11
    assert res.dmarc_policy == "none"
    assert "SPF_EXCEEDS_10_LOOKUPS_11" in res.issues
    assert "DMARC_MONITOR_ONLY_P_NONE" in res.issues
    assert res.verdict == "NEEDS_DNS_FIXES"


def test_email_hygiene_blocks_disposable_and_role_accounts() -> None:
    assert not check_email_hygiene("bad-email").allowed_for_outbound
    assert check_email_hygiene("user@mailinator.com").status == "BLOCKED_DISPOSABLE"
    assert check_email_hygiene("info@acme.de").status == "RISKY_ROLE"
    assert not check_email_hygiene("info@acme.de").allowed_for_outbound
    assert check_email_hygiene("info@acme.de", allow_role_accounts=True).allowed_for_outbound
    assert check_email_hygiene("anna.schmidt@alpenspine.de").status == "SAFE"


def test_validation_retry_self_corrects_initial_slop_attempt() -> None:
    case = GoldenCase("retry-1", "AlpenSpine", "DE", ("DKOU Berlin",))
    provider = MockDeterministicProvider(fail_first_attempt_for=frozenset({"retry-1"}))
    res = generate_validated_hook(case, provider, max_retries=2)
    assert res.passed is True
    assert res.attempts_used == 2
    assert len(res.transcript) == 2
    assert res.transcript[0]["passed"] is False
    assert res.transcript[1]["passed"] is True


def test_30_case_golden_dataset_passes_pass_hat_3() -> None:
    dataset_path = Path(__file__).resolve().parents[1] / "datasets" / "golden_hooks_30.jsonl"
    cases = load_golden_jsonl(dataset_path)
    assert len(cases) == 30
    md, failures, rate = run_eval_suite(cases, MockDeterministicProvider(), k=3)
    assert rate == 1.0
    assert failures == []
    assert "30/30 (100.0%)" in md


def test_firecrawl_fact_extractor_and_end_to_end_webhook_pipeline() -> None:
    md = "# AlpenSpine Systems\nExhibiting at WHX Dubai with DICOM surgical training on Quest 3.\nGDPR compliant."
    facts = extract_evidence_facts(md)
    assert "WHX Dubai" in facts
    assert "DICOM" in facts

    ledger = LeadLedger()
    provider = MockDeterministicProvider()
    event = LeadEventPayload(
        campaign_id="whx-2027",
        email="dr.meier@alpenspine.de",
        first_name="Lukas",
        last_name="Meier",
        company="AlpenSpine",
        domain="alpenspine.de",
        country="DE",
        evidence_facts=facts,
    )
    first = process_lead_event(event, ledger=ledger, provider=provider)
    assert first.accepted is True
    assert first.duplicate is False
    assert first.channel == "LINKEDIN_OR_PHONE_TASK"
    assert first.twenty_bundle is not None
    assert first.twenty_bundle.task is not None
    assert "UWG §7" in str(first.twenty_bundle.task["title"])
    assert first.booking_url is not None and "utm_campaign=whx-2027" in first.booking_url

    # Duplicate webhook retry must be idempotently skipped
    second = process_lead_event(event, ledger=ledger, provider=provider)
    assert second.accepted is True
    assert second.duplicate is True
    assert ledger.count() == 1
