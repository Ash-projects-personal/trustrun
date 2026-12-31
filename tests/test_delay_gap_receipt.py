"""Tests for the delay gap receipt.

Reference scenarios are synthetic with round
numbers; expected values below are computed
by hand from those numbers. The tenant rate
is 100 per day in most cases, so ten delay
days owe 1000 before any cap.
"""

import pytest

from trustrun.delay_gap_receipt import (
    DelayGapRun,
    DelayTermsRow,
    SummaryRow,
    audit_delay_gap,
    audit_run,
    cover_breakdown,
    labeled_rows,
    reference_scenarios,
    summary,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_delay_gap(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _terms(**kwargs):
    defaults = {"project": "project_a",
                "tenant_compensation_rate_per_day": 100,
                "tenant_compensation_cap": 2000,
                "contractor_ld_rate_per_day": 0,
                "contractor_ld_cap": 2000,
                "dsu_requires_physical_damage": True,
                "dsu_limit": 2000,
                "dsu_indemnity_period_days": 30,
                "damage_delay_days": 10,
                "non_damage_delay_days": 0}
    defaults.update(kwargs)
    return DelayTermsRow(**defaults)


def _custom(claims=None, **kwargs):
    return DelayGapRun(
        name="custom", terms=_terms(**kwargs),
        summary=SummaryRow() if claims is None else claims,
        synthetic=True)


def _gap_claims(**kwargs):
    return SummaryRow(**kwargs)


def test_clean_fully_covered_ready():
    receipt = _receipt("clean_fully_covered_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []
    stats = receipt.stats
    assert stats["total_delay_days"] == 10
    assert stats["tenant_compensation_owed"] == 1000
    assert stats["contractor_ld_recoverable"] == 0
    assert stats["dsu_recoverable"] == 1000
    assert stats["total_recoverable_raw"] == 1000
    assert stats["total_cover_capped_at_tenant_owed"] == 1000
    assert stats["excess_cover_over_tenant_owed"] == 0
    assert stats["uncovered_gap"] == 0
    assert stats["uncovered_gap_per_day"] == 0
    assert stats["coverage_share"] == 1.0
    assert stats["uncovered_share"] == 0.0


def test_uncovered_gap_review():
    receipt = _receipt("uncovered_gap_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert _names(receipt.reviews) == [
        "uncovered_gap", "non_damage_days_outside_dsu_trigger"]
    stats = receipt.stats
    # Ten non-damage days: owed 1000, LD 30 a
    # day recovers 300, DSU recovers nothing.
    assert stats["tenant_compensation_owed"] == 1000
    assert stats["contractor_ld_recoverable"] == 300
    assert stats["dsu_recoverable"] == 0
    assert stats["dsu_eligible_days"] == 0
    assert stats["dsu_days_excluded_by_trigger"] == 10
    assert stats["uncovered_gap"] == 700
    assert stats["uncovered_gap_per_day"] == 70
    assert stats["coverage_share"] == 0.3
    assert stats["uncovered_share"] == 0.7
    assert stats["ld_recovery_share"] == 0.3
    assert stats["dsu_recovery_share"] == 0.0
    assert stats["damage_day_share"] == 0.0
    assert stats["non_damage_day_share"] == 1.0


def test_delay_exposure_covered_claim_blocks_over_gap():
    receipt = _receipt("delay_exposure_covered_claim_blocks")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "delay_exposure_covered_claim_over_uncovered_gap"]


def test_dsu_covers_delay_claim_blocks_over_non_damage():
    receipt = _receipt("dsu_covers_delay_claim_over_non_damage")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "dsu_covers_delay_claim_over_non_damage_days"]
    stats = receipt.stats
    # Five damage days covered by DSU at the
    # tenant rate, five non-damage days not.
    assert stats["dsu_eligible_days"] == 5
    assert stats["dsu_covered_days"] == 5
    assert stats["dsu_recoverable"] == 500
    assert stats["uncovered_gap"] == 500
    assert stats["uncovered_gap_per_day"] == 50
    assert stats["coverage_share"] == 0.5


def test_ld_cap_binding_review():
    receipt = _receipt("ld_cap_binding_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "uncovered_gap", "ld_cap_binding",
        "non_damage_days_outside_dsu_trigger"]
    stats = receipt.stats
    # LD 80 a day over ten days is 800
    # uncapped, capped at 300.
    assert stats["contractor_ld_uncapped"] == 800
    assert stats["contractor_ld_recoverable"] == 300
    assert stats["ld_cap_binding"] is True
    assert stats["uncovered_gap"] == 700


def test_dsu_limit_binding_review():
    receipt = _receipt("dsu_limit_binding_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "uncovered_gap", "dsu_limit_binding"]
    stats = receipt.stats
    assert stats["dsu_uncapped"] == 1000
    assert stats["dsu_recoverable"] == 400
    assert stats["dsu_limit_binding"] is True
    assert stats["uncovered_gap"] == 600
    assert stats["coverage_share"] == 0.4


def test_dsu_indemnity_period_binding_review():
    receipt = _receipt("dsu_indemnity_period_binding_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "uncovered_gap", "dsu_indemnity_period_binding"]
    stats = receipt.stats
    # Twenty damage days, indemnity period ten.
    assert stats["total_delay_days"] == 20
    assert stats["tenant_compensation_owed"] == 2000
    assert stats["dsu_eligible_days"] == 20
    assert stats["dsu_covered_days"] == 10
    assert stats["dsu_days_excluded_by_indemnity_period"] == 10
    assert stats["dsu_recoverable"] == 1000
    assert stats["uncovered_gap"] == 1000
    assert stats["uncovered_gap_per_day"] == 50
    assert stats["coverage_share"] == 0.5


def test_dsu_without_damage_trigger_covers_all_days():
    receipt = _receipt("dsu_without_damage_trigger_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["dsu_eligible_days"] == 10
    assert stats["dsu_days_excluded_by_trigger"] == 0
    assert stats["dsu_recoverable"] == 1000
    assert stats["uncovered_gap"] == 0
    assert stats["coverage_share"] == 1.0


def test_tenant_cap_binding_and_excess_review():
    receipt = _receipt("tenant_cap_binding_excess_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "tenant_compensation_cap_binding",
        "excess_cover_over_tenant_owed"]
    stats = receipt.stats
    # Owed uncapped 1000, capped at 600. DSU
    # still recomputes on the tenant rate, so
    # raw cover exceeds the capped amount owed.
    assert stats["tenant_compensation_owed_uncapped"] == 1000
    assert stats["tenant_compensation_owed"] == 600
    assert stats["tenant_compensation_cap_binding"] is True
    assert stats["dsu_recoverable"] == 1000
    assert stats["total_cover_capped_at_tenant_owed"] == 600
    assert stats["excess_cover_over_tenant_owed"] == 400
    assert stats["uncovered_gap"] == 0
    assert stats["coverage_share"] == 1.0
    assert stats["raw_coverage_share"] == pytest.approx(5.0 / 3.0)


def test_claimed_coverage_rate_mismatch_blocks():
    receipt = _receipt("claimed_coverage_rate_mismatch_blocks")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["headline_mismatch"]
    assert receipt.stats["coverage_share"] == 0.3


def test_claimed_coverage_within_tolerance_ready():
    receipt = _receipt("claimed_coverage_within_tolerance_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []


def test_claimed_coverage_at_tolerance_boundary_passes():
    # Half a percentage point of rounding.
    receipt = audit_delay_gap(_custom(claims=_gap_claims(
        claimed_coverage_rate=0.995,
        claimed_label="coverage_share")))
    assert receipt.verdict == "READY"


def test_claimed_coverage_past_tolerance_blocks():
    receipt = audit_delay_gap(_custom(claims=_gap_claims(
        claimed_coverage_rate=0.9949,
        claimed_label="coverage_share")))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["headline_mismatch"]


def test_zero_delay_days_undefined_quantities_are_none():
    receipt = _receipt("zero_delay_days_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["total_delay_days"] == 0
    assert stats["tenant_compensation_owed"] == 0
    assert stats["uncovered_gap"] == 0
    # Undefined, not zero and not guessed.
    assert stats["uncovered_gap_per_day"] is None
    assert stats["coverage_share"] is None
    assert stats["uncovered_share"] is None
    assert stats["raw_coverage_share"] is None
    assert stats["ld_recovery_share"] is None
    assert stats["dsu_recovery_share"] is None
    assert stats["damage_day_share"] is None
    assert stats["non_damage_day_share"] is None


def test_zero_tenant_owed_with_delay_review():
    receipt = _receipt("zero_tenant_owed_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "non_damage_days_outside_dsu_trigger",
        "excess_cover_over_tenant_owed"]
    stats = receipt.stats
    assert stats["tenant_compensation_owed"] == 0
    assert stats["contractor_ld_recoverable"] == 100
    assert stats["dsu_recoverable"] == 0
    assert stats["total_cover_capped_at_tenant_owed"] == 0
    assert stats["excess_cover_over_tenant_owed"] == 100
    assert stats["uncovered_gap"] == 0
    # Gap per day is defined over ten days;
    # shares on a zero owed denominator are not.
    assert stats["uncovered_gap_per_day"] == 0
    assert stats["coverage_share"] is None


def test_generic_headline_over_uncovered_gap_blocks():
    receipt = _receipt("generic_headline_over_uncovered_gap")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "generic_headline_over_uncovered_gap"]
    # The number matches coverage; the generic
    # label promises a covered exposure anyway.
    assert receipt.stats["coverage_share"] == 0.3


def test_headline_without_measurement_blocks():
    receipt = _receipt("headline_without_measurement_blocks")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "headline_without_measurement"]


def test_excess_cover_double_count_review():
    receipt = _receipt("excess_cover_double_count_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "excess_cover_over_tenant_owed"]
    stats = receipt.stats
    # LD 500 plus DSU 1000 against owed 1000:
    # raw components reported, cover capped
    # at owed for the share and the gap.
    assert stats["contractor_ld_recoverable"] == 500
    assert stats["dsu_recoverable"] == 1000
    assert stats["total_recoverable_raw"] == 1500
    assert stats["total_cover_capped_at_tenant_owed"] == 1000
    assert stats["excess_cover_over_tenant_owed"] == 500
    assert stats["coverage_share"] == 1.0
    assert stats["raw_coverage_share"] == 1.5
    assert stats["uncovered_gap"] == 0


def test_non_damage_days_covered_by_ld_still_flag_dsu():
    receipt = _receipt("non_damage_covered_by_ld_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "non_damage_days_outside_dsu_trigger"]
    stats = receipt.stats
    assert stats["contractor_ld_recoverable"] == 1000
    assert stats["dsu_recoverable"] == 0
    assert stats["uncovered_gap"] == 0
    assert stats["coverage_share"] == 1.0


def test_dsu_claim_blocks_even_when_ld_covers_gap():
    receipt = audit_delay_gap(_custom(
        claims=_gap_claims(claims_dsu_covers_delay=True),
        contractor_ld_rate_per_day=100,
        damage_delay_days=0, non_damage_delay_days=10))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "dsu_covers_delay_claim_over_non_damage_days"]
    assert receipt.stats["uncovered_gap"] == 0


def test_covered_claim_passes_when_gap_is_zero():
    receipt = audit_delay_gap(_custom(
        claims=_gap_claims(
            claims_delay_exposure_covered=True),
        contractor_ld_rate_per_day=50))
    # No block; the double-count excess reviews.
    assert receipt.blocks == []
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "excess_cover_over_tenant_owed"]


def test_dsu_claim_passes_on_damage_days_only():
    receipt = audit_delay_gap(_custom(
        claims=_gap_claims(claims_dsu_covers_delay=True)))
    assert receipt.verdict == "READY"


def test_caps_not_binding_flags_false():
    stats = _receipt("clean_fully_covered_ready").stats
    assert stats["tenant_compensation_cap_binding"] is False
    assert stats["ld_cap_binding"] is False
    assert stats["dsu_limit_binding"] is False
    assert stats["dsu_indemnity_period_binding"] is False


def test_caps_exactly_equal_do_not_bind():
    receipt = audit_delay_gap(_custom(
        tenant_compensation_cap=1000, dsu_limit=1000,
        dsu_indemnity_period_days=10))
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["tenant_compensation_cap_binding"] is False
    assert stats["dsu_limit_binding"] is False
    assert stats["dsu_indemnity_period_binding"] is False
    assert stats["tenant_compensation_owed"] == 1000
    assert stats["dsu_recoverable"] == 1000


def test_no_indemnity_period_supplied_does_not_bind():
    receipt = audit_delay_gap(_custom(
        tenant_compensation_cap=10000, dsu_limit=10000,
        dsu_indemnity_period_days=None, damage_delay_days=20))
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["dsu_covered_days"] == 20
    assert stats["dsu_recoverable"] == 2000
    assert stats["dsu_indemnity_period_binding"] is False


def test_no_caps_supplied_do_not_bind():
    receipt = audit_delay_gap(_custom(
        tenant_compensation_cap=None, contractor_ld_cap=None,
        dsu_limit=None, dsu_indemnity_period_days=None))
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["tenant_compensation_cap"] is None
    assert stats["dsu_limit"] is None
    assert stats["coverage_share"] == 1.0


def test_dsu_limit_zero_binds():
    receipt = audit_delay_gap(_custom(dsu_limit=0))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "uncovered_gap", "dsu_limit_binding"]
    assert receipt.stats["dsu_recoverable"] == 0
    assert receipt.stats["uncovered_gap"] == 1000
    assert receipt.stats["coverage_share"] == 0.0


def test_ld_cap_zero_binds():
    receipt = audit_delay_gap(_custom(
        contractor_ld_rate_per_day=50, contractor_ld_cap=0,
        damage_delay_days=0, non_damage_delay_days=10))
    stats = receipt.stats
    assert stats["contractor_ld_uncapped"] == 500
    assert stats["contractor_ld_recoverable"] == 0
    assert stats["ld_cap_binding"] is True
    assert stats["uncovered_gap"] == 1000


def test_fractional_delay_days():
    receipt = audit_delay_gap(_custom(
        contractor_ld_rate_per_day=20,
        damage_delay_days=2.5, non_damage_delay_days=2.5))
    stats = receipt.stats
    assert stats["total_delay_days"] == 5
    assert stats["tenant_compensation_owed"] == 500
    assert stats["contractor_ld_recoverable"] == 100
    assert stats["dsu_recoverable"] == 250
    assert stats["uncovered_gap"] == 150
    assert stats["uncovered_gap_per_day"] == 30
    assert stats["coverage_share"] == pytest.approx(0.7)


def test_coverage_denominator_is_tenant_owed_after_cap():
    receipt = audit_delay_gap(_custom(
        tenant_compensation_cap=600, dsu_limit=300))
    stats = receipt.stats
    # Denominator is owed after the tenant
    # cap, 600, not the uncapped 1000.
    assert stats["tenant_compensation_owed"] == 600
    assert stats["dsu_recoverable"] == 300
    assert stats["coverage_share"] == 0.5
    assert stats["uncovered_gap"] == 300
    assert "tenant compensation owed" in (
        stats["denominators"]["coverage_share"])


def test_claimed_uncovered_share_matches():
    receipt = audit_delay_gap(_custom(
        claims=_gap_claims(claimed_coverage_rate=0.7,
                           claimed_label="uncovered_share"),
        contractor_ld_rate_per_day=30,
        damage_delay_days=0, non_damage_delay_days=10))
    assert receipt.blocks == []
    assert receipt.verdict == "REVIEW"


def test_claimed_ld_and_dsu_shares_checked():
    gap = {"contractor_ld_rate_per_day": 30,
           "damage_delay_days": 0, "non_damage_delay_days": 10}
    ok = audit_delay_gap(_custom(
        claims=_gap_claims(claimed_coverage_rate=0.3,
                           claimed_label="ld_recovery_share"),
        **gap))
    assert ok.blocks == []
    bad = audit_delay_gap(_custom(
        claims=_gap_claims(claimed_coverage_rate=0.3,
                           claimed_label="dsu_recovery_share"),
        **gap))
    assert _names(bad.blocks) == ["headline_mismatch"]


def test_claimed_coverage_label_aliases():
    receipt = audit_delay_gap(_custom(
        claims=_gap_claims(claimed_coverage_rate=1.0,
                           claimed_label="Coverage Rate")))
    assert receipt.verdict == "READY"


def test_claimed_rate_above_one_blocks():
    receipt = audit_delay_gap(_custom(
        claims=_gap_claims(claimed_coverage_rate=1.2,
                           claimed_label="coverage_share")))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["headline_mismatch"]


def test_unlabelled_headline_reviews():
    receipt = audit_delay_gap(_custom(
        claims=_gap_claims(claimed_coverage_rate=1.0,
                           claimed_label="vibes")))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["unlabelled_headline"]


def test_no_claims_summary_reviews():
    receipt = audit_delay_gap(DelayGapRun(
        name="no_summary", terms=_terms(), synthetic=True))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_claims_summary"]


def test_duplicate_summary_reviews():
    receipt = audit_delay_gap(_custom(
        claims=[SummaryRow(), SummaryRow()]))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "duplicate_claims_summary"]


def test_damage_split_dsu_eligible_days():
    receipt = audit_delay_gap(_custom(
        damage_delay_days=3, non_damage_delay_days=7))
    stats = receipt.stats
    assert stats["dsu_eligible_days"] == 3
    assert stats["dsu_days_excluded_by_trigger"] == 7
    assert stats["dsu_recoverable"] == 300
    assert stats["damage_day_share"] == pytest.approx(0.3)
    assert stats["non_damage_day_share"] == pytest.approx(0.7)


def test_indemnity_period_applies_after_trigger():
    receipt = audit_delay_gap(_custom(
        dsu_indemnity_period_days=3,
        damage_delay_days=5, non_damage_delay_days=5))
    stats = receipt.stats
    assert stats["dsu_eligible_days"] == 5
    assert stats["dsu_covered_days"] == 3
    assert stats["dsu_days_excluded_by_indemnity_period"] == 2
    assert stats["dsu_recoverable"] == 300
    # Without the damage trigger the same
    # indemnity period caps ten eligible days.
    open_trigger = audit_delay_gap(_custom(
        dsu_requires_physical_damage=False,
        dsu_indemnity_period_days=3,
        damage_delay_days=5, non_damage_delay_days=5))
    assert open_trigger.stats["dsu_eligible_days"] == 10
    assert open_trigger.stats["dsu_covered_days"] == 3
    assert open_trigger.stats["dsu_recoverable"] == 300


def test_illustrative_anchor_fixture():
    # Illustrative anchor fixture only, from
    # the credited report's shape: 120 delay
    # days, tenant compensation capped at
    # 86M, LD recoverable inside 6-12M, gap
    # inside 74-80M. Arithmetic is exact from
    # the supplied rates and caps below; no
    # anchor number enters the module's math.
    receipt = audit_delay_gap(_custom(
        tenant_compensation_rate_per_day=1000000,
        tenant_compensation_cap=86000000,
        contractor_ld_rate_per_day=100000,
        contractor_ld_cap=9000000,
        dsu_limit=50000000,
        damage_delay_days=0, non_damage_delay_days=120))
    stats = receipt.stats
    assert stats["total_delay_days"] == 120
    assert stats["tenant_compensation_owed"] == 86000000
    assert stats["contractor_ld_uncapped"] == 12000000
    assert stats["contractor_ld_recoverable"] == 9000000
    assert stats["dsu_recoverable"] == 0
    assert stats["uncovered_gap"] == 77000000
    assert stats["coverage_share"] == pytest.approx(
        9000000.0 / 86000000.0)
    assert stats["tenant_compensation_cap_binding"] is True
    assert stats["ld_cap_binding"] is True


def test_dict_nested_accepted():
    receipt = audit_delay_gap({
        "name": "dict_run",
        "terms": {
            "project": "project_a",
            "tenant_compensation_rate_per_day": 100,
            "contractor_ld_rate_per_day": 30,
            "damage_delay_days": 0,
            "non_damage_delay_days": 10},
        "summary": {"claims_delay_exposure_covered": True},
        "synthetic": True})
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "delay_exposure_covered_claim_over_uncovered_gap"]


def test_dict_flat_with_aliases_accepted():
    receipt = audit_delay_gap({
        "name": "flat_run",
        "tenant_rate_per_day": 100,
        "ld_rate_per_day": 0,
        "damage_days": 10,
        "non_damage_days": 0,
        "claimed_rate": 1.0,
        "claimed_label": "coverage_share",
        "synthetic": True})
    assert receipt.verdict == "READY"
    assert receipt.stats["coverage_share"] == 1.0


def test_terms_alone_and_list_forms_accepted():
    alone = audit_run(_terms())
    # No summary row, so claims are undeclared.
    assert alone.verdict == "REVIEW"
    assert _names(alone.reviews) == ["no_claims_summary"]
    pair = audit_run([_terms(), SummaryRow(
        claims_delay_exposure_covered=True)])
    assert pair.verdict == "READY"


def test_name_override():
    receipt = audit_delay_gap(_custom(), name="renamed")
    assert receipt.name == "renamed"


def test_breakdown_and_summary():
    run = _run("uncovered_gap_review")
    breakdown = cover_breakdown(run)
    assert breakdown["tenant_compensation_owed"] == 1000
    assert breakdown["contractor_ld_recoverable"] == 300
    assert breakdown["uncovered_gap"] == 700
    assert breakdown["coverage_share"] == 0.3
    text = summary(audit_delay_gap(run))
    assert "uncovered_gap_review: REVIEW" in text
    assert "gap 700.00" in text


def test_receipt_to_dict_carries_prior_art():
    receipt = _receipt("clean_fully_covered_ready")
    as_dict = receipt.to_dict()
    assert as_dict["verdict"] == "READY"
    names = [entry["name"] for entry in as_dict["prior_art"]]
    assert "STL Partners When Days Cost Millions" in names
    assert "Munich Re LD cover" in names
    assert receipt["name"] == "clean_fully_covered_ready"
    assert "coverage_share" in receipt.stats["denominators"]
    assert "dsu_recoverable" in receipt.stats["cover_basis"]


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios())
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "delay_gap_receipt"
               for row in rows)
    by_name = dict((row["scenario"], row) for row in rows)
    clean = by_name["clean_fully_covered_ready"]
    assert clean["verdict"] == "READY"
    assert clean["coverage_share"] == 1.0
    zero = by_name["zero_delay_days_ready"]
    assert zero["coverage_share"] is None
    assert zero["uncovered_gap_per_day"] is None
    gap = by_name["uncovered_gap_review"]
    assert gap["verdict"] == "REVIEW"
    assert gap["uncovered_gap"] == 700


def test_validation_rejects_bad_terms():
    with pytest.raises(ValueError):
        _terms(tenant_compensation_rate_per_day=-1)
    with pytest.raises(ValueError):
        _terms(contractor_ld_rate_per_day=-5)
    with pytest.raises(ValueError):
        _terms(tenant_compensation_cap=-1)
    with pytest.raises(ValueError):
        _terms(contractor_ld_cap=-1)
    with pytest.raises(ValueError):
        _terms(dsu_limit=-1)
    with pytest.raises(ValueError):
        _terms(dsu_indemnity_period_days=-1)
    with pytest.raises(ValueError):
        _terms(damage_delay_days=-1)
    with pytest.raises(ValueError):
        _terms(non_damage_delay_days=-0.5)
    with pytest.raises(ValueError):
        _terms(tenant_compensation_rate_per_day=True)
    with pytest.raises(ValueError):
        _terms(tenant_compensation_rate_per_day="100")
    with pytest.raises(ValueError):
        _terms(dsu_limit=float("inf"))
    with pytest.raises(ValueError):
        _terms(damage_delay_days=float("nan"))
    with pytest.raises(ValueError):
        _terms(dsu_requires_physical_damage=1)
    with pytest.raises(ValueError):
        _terms(project="")


def test_validation_rejects_bad_summary_and_run():
    with pytest.raises(ValueError):
        SummaryRow(claimed_coverage_rate=float("inf"))
    with pytest.raises(ValueError):
        SummaryRow(claims_delay_exposure_covered=1)
    with pytest.raises(ValueError):
        SummaryRow(claims_dsu_covers_delay="yes")
    with pytest.raises(ValueError):
        DelayGapRun(name="no_terms")
    with pytest.raises(ValueError):
        audit_delay_gap(42)
    with pytest.raises(ValueError):
        audit_delay_gap([_terms(), SummaryRow(), SummaryRow()])


def test_validation_rejects_alias_and_shape_conflicts():
    with pytest.raises(ValueError):
        audit_delay_gap({
            "tenant_rate_per_day": 100,
            "tenant_compensation_rate_per_day": 100,
            "contractor_ld_rate_per_day": 0})
    with pytest.raises(ValueError):
        audit_delay_gap({
            "terms": {"tenant_compensation_rate_per_day": 100,
                      "contractor_ld_rate_per_day": 0},
            "damage_delay_days": 10})
    with pytest.raises(ValueError):
        audit_delay_gap({
            "tenant_compensation_rate_per_day": 100,
            "contractor_ld_rate_per_day": 0,
            "mystery_field": 1})
