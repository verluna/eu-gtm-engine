"""Unit & golden-set tests for eu-gtm-engine."""
from eu_gtm_engine.dns_audit import score_domain_health
from eu_gtm_engine.eval_harness import GoldenCase, evaluate_pass_hat_k
from eu_gtm_engine.guardrails import route_lead_by_jurisdiction, validate_outreach_hook
from eu_gtm_engine.ledger import LeadLedger


def test_dach_uwg_blocks_cold_email_without_opt_in() -> None:
    for country in ("DE", "Germany", "at", "CH"):
        decision = route_lead_by_jurisdiction(country, explicit_opt_in=False)
        assert decision.channel == "LINKEDIN_OR_PHONE_TASK"
        assert "UWG" in decision.reason


def test_dach_opt_in_and_non_dach_allow_email() -> None:
    assert route_lead_by_jurisdiction("DE", explicit_opt_in=True).channel == "COLD_EMAIL_ALLOWED"
    assert route_lead_by_jurisdiction("UK", explicit_opt_in=False).channel == "COLD_EMAIL_ALLOWED"
    assert route_lead_by_jurisdiction("AE", explicit_opt_in=False).channel == "COLD_EMAIL_ALLOWED"


def test_hook_guardrail_rejects_slop_mdr_claims_and_em_dashes() -> None:
    bad = validate_outreach_hook(
        "We are thrilled to revolutionize spine labs\u2014and diagnose patients with cutting-edge VR.",
        max_words=18,
    )
    assert not bad.passed
    assert any("AI_SLOP_TERM" in v for v in bad.violations)
    assert any("PROHIBITED_MDR_CLAIM" in v for v in bad.violations)
    assert "CONTAINS_EM_DASH" in bad.violations


def test_hook_guardrail_accepts_grounded_concise_copy() -> None:
    good = validate_outreach_hook(
        "Saw Acme Spine is exhibiting at WHX Dubai; we pre-load DICOM trauma labs on Quest headsets.",
        max_words=18,
        allowed_facts=("WHX Dubai", "DICOM"),
    )
    assert good.passed
    assert good.word_count <= 18


def test_idempotent_ledger_prevents_duplicate_enrollment() -> None:
    ledger = LeadLedger()
    first = ledger.record_enrollment(
        campaign_id="whx-2027",
        email="Director@OrthoExample.com",
        country="AE",
        channel="COLD_EMAIL_ALLOWED",
        hook="Saw OrthoExample on the WHX Dubai spine exhibitor list.",
    )
    second = ledger.record_enrollment(
        campaign_id="whx-2027",
        email="director@orthoexample.com ",
        country="AE",
        channel="COLD_EMAIL_ALLOWED",
        hook="Duplicate retry payload.",
    )
    assert first.inserted is True
    assert second.inserted is False
    assert first.idempotency_key == second.idempotency_key
    assert ledger.count() == 1


def test_dns_preflight_blocks_young_domain_for_warmup() -> None:
    records = {
        ("tryacme.de", "MX"): ["10 mx.google.com"],
        ("tryacme.de", "TXT"): ["v=spf1 include:_spf.google.com ~all"],
        ("_dmarc.tryacme.de", "TXT"): ["v=DMARC1; p=quarantine;"],
        ("google._domainkey.tryacme.de", "TXT"): ["v=DKIM1; k=rsa; p=MIIBIjANBgkq"],
    }
    res = score_domain_health(
        "tryacme.de",
        lambda name, rtype: records.get((name, rtype), []),
        age_days=9,
        redirect_final_url="https://acme.de/pilot",
        expected_redirect_substring="acme.de/pilot",
    )
    assert res.score == 100
    assert res.verdict == "WARMUP_ONLY"


def test_pass_hat_3_eval_harness_requires_all_k_trials_to_pass() -> None:
    cases = [
        GoldenCase("c1", "SpineCorp", "UK", ("WHX Dubai",)),
        GoldenCase("c2", "TraumaMed", "US", ("AAOS",)),
    ]

    def flaky_generator(case: GoldenCase, trial: int) -> tuple[str, int, int]:
        if case.case_id == "c2" and trial == 2:
            return ("We are thrilled to revolutionize TraumaMed!", 300, 40)
        return (f"Saw {case.company} on the {case.evidence_facts[0]} exhibitor list.", 300, 35)

    summary = evaluate_pass_hat_k(cases, flaky_generator, k=3)
    assert summary.pass_at_k_cases == 1
    assert summary.pass_hat_k_rate == 0.5
    assert summary.estimated_cost_per_1k_leads_usd > 0
