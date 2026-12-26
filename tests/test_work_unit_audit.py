import pytest

from trustrun.work_unit_audit import (
    PRIOR_ART_REGISTRY,
    REFERENCE_LEDGERS,
    UnitLedger,
    audit_ledger,
    compare_ledgers,
    rank_by_reconciliation,
)


def _ready(**overrides):
    fields = dict(
        unit_basis="outcome", duplicate_units=0,
        restated_prior_units=0, acquired_units=0,
        verified_outcomes=8000, reopened_outcomes=160,
        escalated_tasks=1000, billed_units=8200,
        total_cost=8200.0,
        baseline_cost_per_outcome=6.40,
        definition_changed=False, owner_named=True)
    fields.update(overrides)
    return UnitLedger("ledger", 10000, 8200, **fields)


def test_reference_arms_verdicts():
    verdicts = {r.name: audit_ledger(r)["verdict"]
                for r in REFERENCE_LEDGERS}
    assert verdicts[
        "activity-inflated-control"] == "BLOCK"
    assert verdicts["mixed-meter-control"] == "REVIEW"
    assert verdicts[
        "outcome-meter-control"] == "READY"
    assert verdicts[
        "unreported-verification-control"] == "REVIEW"
    assert verdicts["silent-vendor-control"] == "BLOCK"


def test_reference_arms_synthetic_labelled():
    for ledger in REFERENCE_LEDGERS:
        receipt = audit_ledger(ledger)
        assert receipt["synthetic"] is True
        assert "synthetic_reference" in receipt["flags"]


def test_prior_art_registry_credits_sources():
    names = " ".join(e["name"] + " " + e["author"]
                     for e in PRIOR_ART_REGISTRY)
    assert "Salesforce" in names
    assert "Monetizely" in names
    assert "FoundrySoft" in names
    results = PRIOR_ART_REGISTRY[1]["finding"]
    assert "7.2 billion" in results
    assert "Fin and Qualified" in results


def test_ready_baseline():
    receipt = audit_ledger(_ready())
    assert receipt["verdict"] == "READY"
    assert receipt["net_verified_outcomes"] == 7840
    assert receipt["unreported_fields"] == ()
    assert receipt["outcome_yield"] == pytest.approx(
        8000 / 8200)


def test_units_per_verified_outcome():
    receipt = audit_ledger(_ready())
    assert receipt[
        "units_per_verified_outcome"] == pytest.approx(
            8200 / 8000)


def test_billed_zero_verified_blocks():
    receipt = audit_ledger(_ready(verified_outcomes=0,
                                  reopened_outcomes=0))
    assert receipt["verdict"] == "BLOCK"
    assert "billed_zero_verified" in receipt["flags"]


def test_unbilled_zero_verified_does_not_block():
    receipt = audit_ledger(_ready(verified_outcomes=0,
                                  reopened_outcomes=0,
                                  billed_units=0))
    assert "billed_zero_verified" not in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_yield_below_block_floor_blocks_when_billed():
    receipt = audit_ledger(_ready(verified_outcomes=500,
                                  reopened_outcomes=0))
    assert receipt["verdict"] == "BLOCK"
    assert "yield_below_block" in receipt["flags"]


def test_yield_low_caps_review():
    receipt = audit_ledger(_ready(verified_outcomes=3000,
                                  reopened_outcomes=0))
    assert receipt["verdict"] == "REVIEW"
    assert "yield_low" in receipt["flags"]


def test_activity_basis_caps_review():
    receipt = audit_ledger(_ready(unit_basis="activity"))
    assert receipt["verdict"] == "REVIEW"
    assert "unit_basis_not_outcome" in receipt["flags"]


def test_unknown_basis_caps_review():
    receipt = audit_ledger(_ready(unit_basis="unknown"))
    assert receipt["verdict"] == "REVIEW"


def test_duplicate_units_high_blocks():
    receipt = audit_ledger(_ready(duplicate_units=1000))
    assert receipt["verdict"] == "BLOCK"
    assert "duplicate_units_high" in receipt["flags"]


def test_any_duplicate_units_caps_review():
    receipt = audit_ledger(_ready(duplicate_units=1))
    assert receipt["verdict"] == "REVIEW"
    assert "duplicate_units" in receipt["flags"]


def test_undisclosed_restatement_high_blocks():
    receipt = audit_ledger(
        _ready(restated_prior_units=3000))
    assert receipt["verdict"] == "BLOCK"
    assert ("undisclosed_restatement_high"
            in receipt["flags"])


def test_undisclosed_restatement_caps_review():
    receipt = audit_ledger(
        _ready(restated_prior_units=500))
    assert receipt["verdict"] == "REVIEW"
    assert "undisclosed_restatement" in receipt["flags"]


def test_disclosed_restatement_caps_review_not_block():
    receipt = audit_ledger(
        _ready(restated_prior_units=3000,
               definition_changed=True))
    assert receipt["verdict"] == "REVIEW"
    assert "restated_prior_units" in receipt["flags"]


def test_negative_restatement_uses_absolute_share():
    receipt = audit_ledger(
        _ready(restated_prior_units=-3000))
    assert receipt["restatement_share"] == pytest.approx(
        3000 / 8200)
    assert receipt["verdict"] == "BLOCK"


def test_acquired_units_high_caps_review():
    receipt = audit_ledger(_ready(acquired_units=2000))
    assert receipt["verdict"] == "REVIEW"
    assert "acquired_units_high" in receipt["flags"]


def test_any_acquired_units_flagged():
    receipt = audit_ledger(_ready(acquired_units=10))
    assert "acquired_units_included" in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_reopen_rate_high_caps_review():
    receipt = audit_ledger(
        _ready(reopened_outcomes=1000))
    assert receipt["verdict"] == "REVIEW"
    assert "reopen_rate_high" in receipt["flags"]
    assert receipt["net_verified_outcomes"] == 7000


def test_escalation_rate_high_caps_review():
    receipt = audit_ledger(_ready(escalated_tasks=4000))
    assert receipt["verdict"] == "REVIEW"
    assert "escalation_rate_high" in receipt["flags"]


def test_billed_declared_gap_caps_review():
    receipt = audit_ledger(_ready(billed_units=9000))
    assert receipt["verdict"] == "REVIEW"
    assert "billed_declared_gap" in receipt["flags"]


def test_cost_above_baseline_caps_review():
    receipt = audit_ledger(_ready(total_cost=100000.0))
    assert receipt["verdict"] == "REVIEW"
    assert "cost_above_baseline" in receipt["flags"]
    assert receipt["cost_vs_baseline"] > 1.0


def test_cost_per_net_verified_uses_net_outcomes():
    receipt = audit_ledger(_ready())
    assert receipt[
        "cost_per_net_verified_outcome"
    ] == pytest.approx(8200.0 / 7840)


def test_unreported_verified_caps_review():
    receipt = audit_ledger(
        _ready(verified_outcomes=None,
               reopened_outcomes=None))
    assert receipt["verdict"] == "REVIEW"
    assert receipt["outcome_yield"] is None
    assert "verified_outcomes" in (
        receipt["unreported_fields"])


def test_unreported_is_not_zero():
    receipt = audit_ledger(
        _ready(verified_outcomes=None,
               reopened_outcomes=None))
    assert "billed_zero_verified" not in receipt["flags"]


def test_owner_not_named_caps_review():
    receipt = audit_ledger(_ready(owner_named=None))
    assert receipt["verdict"] == "REVIEW"
    assert "owner_not_named" in receipt["flags"]


def test_small_ledger_caps_review():
    ledger = UnitLedger(
        "small", 100, 90, unit_basis="outcome",
        verified_outcomes=90, reopened_outcomes=0,
        escalated_tasks=0, billed_units=90,
        total_cost=90.0, baseline_cost_per_outcome=6.4,
        definition_changed=False, owner_named=True)
    receipt = audit_ledger(ledger)
    assert receipt["verdict"] == "REVIEW"
    assert "small_ledger" in receipt["flags"]


def test_zero_reopen_rule_of_three_bound():
    receipt = audit_ledger(_ready(reopened_outcomes=0))
    assert receipt[
        "zero_reopen_upper_bound"] == pytest.approx(
            3.0 / 8000)


def test_no_zero_bound_when_reopens_reported():
    receipt = audit_ledger(_ready())
    assert receipt["zero_reopen_upper_bound"] is None


def test_completion_rate_over_attempted():
    receipt = audit_ledger(_ready())
    assert receipt["completion_rate"] == pytest.approx(0.8)


def test_invalid_attempted_tasks():
    with pytest.raises(ValueError):
        UnitLedger("x", 0, 100)


def test_invalid_declared_units():
    with pytest.raises(ValueError):
        UnitLedger("x", 100, 0)


def test_invalid_unit_basis():
    with pytest.raises(ValueError):
        UnitLedger("x", 100, 100, unit_basis="tokens")


def test_verified_exceeds_attempted_rejected():
    with pytest.raises(ValueError):
        _ready(verified_outcomes=10001)


def test_reopened_exceeds_verified_rejected():
    with pytest.raises(ValueError):
        _ready(reopened_outcomes=8001)


def test_duplicate_exceeds_declared_rejected():
    with pytest.raises(ValueError):
        _ready(duplicate_units=8201)


def test_negative_cost_rejected():
    with pytest.raises(ValueError):
        _ready(total_cost=-1.0)


def test_compare_same_basis_deltas():
    base = _ready()
    base.name = "base"
    better = _ready(verified_outcomes=8200,
                    reopened_outcomes=0)
    better.name = "better"
    result = compare_ledgers([base, better],
                             baseline="base")
    assert result["valid_comparison"] is True
    delta = result["deltas_vs_baseline"]["better"]
    assert delta["outcome_yield_delta"] > 0
    assert result["cleanest_run"] == "better"


def test_compare_mismatched_basis_invalid():
    other = _ready(unit_basis="activity")
    other.name = "other"
    result = compare_ledgers([_ready(), other])
    assert result["valid_comparison"] is False
    assert result["deltas_vs_baseline"] == {}
    assert "invalid_comparison" in result["flags"]


def test_compare_mismatched_pool_invalid():
    other = UnitLedger(
        "other", 5000, 4100, unit_basis="outcome",
        verified_outcomes=4000, reopened_outcomes=0,
        escalated_tasks=0, billed_units=4100,
        total_cost=4100.0,
        baseline_cost_per_outcome=6.4,
        definition_changed=False, owner_named=True)
    result = compare_ledgers([_ready(), other])
    assert result["valid_comparison"] is False


def test_compare_unknown_baseline_rejected():
    with pytest.raises(ValueError):
        compare_ledgers([_ready(), _ready()],
                        baseline="nope")


def test_compare_needs_two_ledgers():
    with pytest.raises(ValueError):
        compare_ledgers([_ready()])


def test_rank_reference_arms_block_last():
    ranked = rank_by_reconciliation()
    assert ranked[0] == "outcome-meter-control"
    assert set(ranked[-2:]) == {
        "activity-inflated-control",
        "silent-vendor-control"}


def test_compare_reference_verdict_block():
    result = compare_ledgers(list(REFERENCE_LEDGERS))
    assert result["verdict"] == "BLOCK"
    assert result["baseline"] == (
        "activity-inflated-control")
    assert "billed_zero_verified" in result["flags"]
