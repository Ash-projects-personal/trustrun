"""Tests for the till bound receipt.

Reference scenarios are synthetic with round numbers; expected
values are computed by hand. Default row: 1000 refunds averaging
80, largest 240, approval required above 250 and fully enforced.
Gross money 80000, largest unapproved 240, unapproved-capable
exposure 80000, coverage 1.0 on both bases.
"""

import pytest

from trustrun.till_bound_receipt import (
    ActionRow,
    SummaryRow,
    TillBoundRun,
    audit_run,
    audit_till_bound,
    labeled_rows,
    reference_scenarios,
    summary,
    till_bound_breakdown,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_till_bound(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _action(**overrides):
    values = {"action_id": "refund", "action_type": "refund",
              "money_moving": True, "transaction_count": 1000.0,
              "average_amount": 80.0, "max_amount": 240.0,
              "approval_threshold": 250.0,
              "approval_required": True,
              "enforcement": "fully_enforced",
              "approved_share": None}
    values.update(overrides)
    return ActionRow(**values)


def _audit(actions=None, claims=None, period_days=30.0):
    return audit_till_bound(TillBoundRun(
        actions=[_action()] if actions is None else actions,
        period_days=period_days,
        summary=claims if claims is not None else SummaryRow()))


def test_clean_governed_ready():
    receipt = _receipt("clean_governed_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == [] and receipt.reviews == []


def test_default_arithmetic():
    entry = _receipt("clean_governed_ready").stats["actions"][0]
    assert entry["gross_money"] == 80000.0
    assert entry["largest_single_unapproved_amount"] == 240.0
    assert entry["unapproved_capable_exposure"] == 80000.0
    assert entry["measured_unapproved_exposure"] is None
    assert entry["unapproved_above_threshold_exposure"] == 0.0
    assert entry["largest_amount_above_threshold"] == 0.0


def test_default_coverage_and_per_day():
    stats = _receipt("clean_governed_ready").stats
    assert stats["count_weighted_enforcement_coverage"] == 1.0
    assert stats["money_weighted_enforcement_coverage"] == 1.0
    assert stats["total_transactions"] == 1000.0
    assert stats["total_unapproved_capable_exposure_per_day"] == \
        pytest.approx(80000.0 / 30.0)


def test_threshold_caps_largest_and_capable():
    entry = _audit([_action(average_amount=300.0,
                            max_amount=900.0)]).stats["actions"][0]
    assert entry["gross_money"] == 300000.0
    assert entry["largest_single_unapproved_amount"] == 250.0
    assert entry["unapproved_capable_exposure"] == 250000.0


def test_zero_threshold_means_every_action_approved():
    receipt = _receipt("no_unapproved_every_action_approved_ready")
    assert receipt.verdict == "READY"
    entry = receipt.stats["actions"][0]
    assert entry["largest_single_unapproved_amount"] == 0.0
    assert entry["unapproved_capable_exposure"] == 0.0


def test_no_threshold_fully_enforced_largest_zero_but_review():
    receipt = _audit([_action(approval_threshold=None,
                              max_amount=900.0)])
    entry = receipt.stats["actions"][0]
    assert entry["largest_single_unapproved_amount"] == 0.0
    assert entry["unapproved_capable_exposure"] == 0.0
    assert "approval_threshold_unstated" in _names(receipt.reviews)
    assert receipt.verdict == "REVIEW"


def test_policy_only_governed_blocks_and_stacks():
    receipt = _receipt("policy_only_governed_block")
    names = _names(receipt.blocks)
    assert receipt.verdict == "BLOCK"
    assert "governed_not_fully_enforced" in names
    assert "fully_governed_not_fully_enforced" in names
    assert "unenforced_approval_policy" in names


def test_policy_only_exposure_is_full_gross():
    entry = _receipt("policy_only_governed_block") \
        .stats["actions"][0]
    assert entry["gross_money"] == 20000.0
    assert entry["unapproved_capable_exposure"] == 20000.0
    assert entry["largest_single_unapproved_amount"] == 900.0
    assert entry["largest_amount_above_threshold"] == 800.0
    assert entry["unapproved_above_threshold_exposure"] == 0.0


def test_no_unapproved_below_threshold_blocks():
    receipt = _receipt("no_unapproved_below_threshold_block")
    assert "no_unapproved_contradicted" in _names(receipt.blocks)


def test_exposure_cap_exceeded_blocks():
    receipt = _receipt("exposure_cap_exceeded_block")
    assert "exposure_cap_exceeded" in _names(receipt.blocks)


def test_exposure_cap_at_total_passes():
    receipt = _audit(claims=SummaryRow(claims_exposure_cap=80000.0))
    assert receipt.verdict == "READY"


def test_exposure_cap_within_tolerance_passes():
    receipt = _audit(claims=SummaryRow(claims_exposure_cap=79500.0))
    assert "exposure_cap_exceeded" not in _names(receipt.blocks)


def test_single_action_cap_exceeded_blocks():
    receipt = _receipt("single_action_cap_exceeded_block")
    assert "single_action_cap_exceeded" in _names(receipt.blocks)


def test_coverage_below_claim_blocks_both_bases():
    receipt = _receipt("coverage_below_claim_block")
    names = _names(receipt.blocks)
    assert "count_coverage_below_claim" in names
    assert "money_coverage_below_claim" in names
    stats = receipt.stats
    assert stats["count_weighted_enforcement_coverage"] == \
        pytest.approx(1000.0 / 1500.0)
    assert stats["money_weighted_enforcement_coverage"] == \
        pytest.approx(0.8)


def test_coverage_claim_at_recomputed_passes():
    receipt = _audit(
        actions=[_action(),
                 _action(action_id="reprice",
                         transaction_count=500.0,
                         average_amount=40.0, max_amount=900.0,
                         approval_threshold=100.0,
                         enforcement="partial")],
        claims=SummaryRow(claims_money_coverage_at_least=0.8))
    assert "money_coverage_below_claim" not in _names(receipt.blocks)


def test_coverage_within_tolerance_passes():
    receipt = _audit(claims=SummaryRow(
        claims_money_coverage_at_least=1.0))
    assert receipt.verdict == "READY"


def test_above_threshold_exposure_blocks():
    receipt = _receipt("above_threshold_exposure_block")
    entry = receipt.stats["actions"][0]
    assert entry["unapproved_above_threshold_exposure"] == 50000.0
    assert "no_above_threshold_contradicted" in \
        _names(receipt.blocks)
    assert "partial_approval_enforcement" in _names(receipt.reviews)


def test_measured_unapproved_exposure_and_blocks():
    receipt = _receipt("measured_unapproved_block")
    entry = receipt.stats["actions"][0]
    assert entry["measured_unapproved_exposure"] == 60000.0
    names = _names(receipt.blocks)
    assert "no_unapproved_measured" in names
    assert "no_unapproved_contradicted" in names
    assert "headline_mismatch" not in names


def test_unknown_enforcement_governed_blocks():
    receipt = _receipt("unknown_enforcement_governed_block")
    assert "governed_unmeasured" in _names(receipt.blocks)
    assert "enforcement_unstated" in _names(receipt.reviews)


def test_generic_headline_blocks():
    receipt = _receipt("generic_headline_block")
    assert "generic_headline" in _names(receipt.blocks)


def test_unknown_action_blocks_by_name():
    receipt = _receipt("unknown_action_block")
    assert "governed_unknown_action" in _names(receipt.blocks)
    assert "ghost" in receipt.blocks[0]


def test_unmeasured_exposure_cap_blocks():
    receipt = _receipt("unmeasured_exposure_cap_block")
    assert "exposure_cap_unmeasured" in _names(receipt.blocks)
    stats = receipt.stats
    assert stats["total_unapproved_capable_exposure"] is None
    assert stats["total_gross_money"] is None


def test_partial_enforcement_review_only():
    receipt = _receipt("partial_enforcement_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert "partial_approval_enforcement" in _names(receipt.reviews)


def test_empty_case_review():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["empty_case"]
    assert receipt.stats["total_unapproved_capable_exposure"] is None


def test_aggregate_none_with_measured_subtotal():
    receipt = _audit(actions=[
        _action(),
        _action(action_id="order", average_amount=None)])
    stats = receipt.stats
    assert stats["total_unapproved_capable_exposure"] is None
    assert stats["total_unapproved_capable_exposure_measured"] == \
        80000.0
    assert stats["money_weighted_enforcement_coverage"] is None
    assert stats["count_weighted_enforcement_coverage"] == 1.0


def test_largest_none_when_any_row_unmeasured():
    receipt = _audit(actions=[
        _action(),
        _action(action_id="order", max_amount=None,
                enforcement="partial")])
    stats = receipt.stats
    assert stats["largest_single_unapproved_amount"] is None
    assert stats["largest_single_unapproved_amount_measured"] == 240.0


def test_single_action_cap_unmeasured_blocks():
    receipt = _audit(
        actions=[_action(max_amount=None, enforcement="partial")],
        claims=SummaryRow(claims_single_action_cap=250.0))
    assert "single_action_cap_unmeasured" in _names(receipt.blocks)


def test_coverage_unmeasured_blocks():
    receipt = _audit(
        actions=[_action(transaction_count=None)],
        claims=SummaryRow(claims_count_coverage_at_least=0.9))
    assert "count_coverage_unmeasured" in _names(receipt.blocks)


def test_headline_mismatch_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=1.0,
        claimed_label="total_unapproved_capable_exposure"))
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_unknown_quantity_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=1.0, claimed_label="refund_rate"))
    assert "headline_unknown_quantity" in _names(receipt.blocks)


def test_headline_unmeasured_blocks():
    receipt = _audit(
        actions=[_action(average_amount=None)],
        claims=SummaryRow(claimed_value=80000.0,
                          claimed_label="total_gross_money"))
    assert "headline_unmeasured" in _names(receipt.blocks)


def test_fully_governed_no_money_rows_blocks():
    receipt = _audit(
        actions=[_action(money_moving=False)],
        claims=SummaryRow(claims_fully_governed=True))
    assert "fully_governed_no_money_moving_rows" in \
        _names(receipt.blocks)


def test_fully_governed_ignores_non_money_rows():
    receipt = _audit(
        actions=[_action(),
                 _action(action_id="lookup", money_moving=False,
                         enforcement="none",
                         approval_required=False)],
        claims=SummaryRow(claims_fully_governed=True))
    assert receipt.verdict == "READY"


def test_unenforced_policy_no_transactions_no_block():
    receipt = _audit(actions=[_action(
        enforcement="policy_only", transaction_count=0.0)])
    assert "unenforced_approval_policy" not in _names(receipt.blocks)


def test_none_enforcement_blocks_structurally():
    receipt = _audit(actions=[_action(enforcement="none")])
    assert "unenforced_approval_policy" in _names(receipt.blocks)


def test_approval_not_required_no_structural_block():
    receipt = _audit(actions=[_action(
        enforcement="none", approval_required=False)])
    assert receipt.blocks == []
    entry = receipt.stats["actions"][0]
    assert entry["unapproved_capable_exposure"] == 80000.0
    assert entry["unapproved_above_threshold_exposure"] is None


def test_measured_contradiction_blocks():
    receipt = _audit(actions=[_action(
        approval_threshold=None, approved_share=0.5)])
    assert "measured_unapproved_despite_full_enforcement" in \
        _names(receipt.blocks)


def test_no_above_threshold_unstated_threshold_blocks():
    receipt = _audit(
        actions=[_action(approval_threshold=None)],
        claims=SummaryRow(
            claims_no_unapproved_above_threshold=True))
    assert "no_above_threshold_threshold_unstated" in \
        _names(receipt.blocks)


def test_no_unapproved_unmeasured_blocks():
    receipt = _audit(
        actions=[_action(max_amount=None, enforcement="partial")],
        claims=SummaryRow(claims_no_unapproved_action=True))
    assert "no_unapproved_unmeasured" in _names(receipt.blocks)


def test_enforcement_aliases_normalise():
    assert _action(enforcement="full").enforcement == \
        "fully_enforced"
    assert _action(enforcement="Policy Only").enforcement == \
        "policy_only"
    assert _action(enforcement=None).enforcement == "unknown"


def test_invalid_enforcement_raises():
    with pytest.raises(ValueError):
        _action(enforcement="mostly")


def test_max_below_average_raises():
    with pytest.raises(ValueError):
        _action(average_amount=300.0, max_amount=240.0)


def test_negative_amount_raises():
    with pytest.raises(ValueError):
        _action(average_amount=-1.0)


def test_approved_share_out_of_range_raises():
    with pytest.raises(ValueError):
        _action(approved_share=1.5)


def test_bool_is_not_a_number():
    with pytest.raises(ValueError):
        _action(transaction_count=True)


def test_duplicate_action_id_raises():
    with pytest.raises(ValueError):
        TillBoundRun(actions=[_action(), _action()])


def test_malformed_claim_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_governed=[{"action_id": "refund",
                                     "extra": 1}])


def test_claimed_value_without_label_raises():
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=1.0)


def test_coverage_claim_out_of_range_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_money_coverage_at_least=1.2)


def test_dict_rows_and_aliases():
    receipt = audit_till_bound({
        "actions": [{"id": "refund", "count": 1000,
                     "avg_amount": 80, "max_amount": 240,
                     "threshold": 250, "requires_approval": True,
                     "enforcement": "fully_enforced"}],
        "claims_governed": ["refund"]})
    assert receipt.verdict == "READY"
    assert receipt.stats["total_gross_money"] == 80000.0


def test_unknown_dict_field_raises():
    with pytest.raises(ValueError):
        audit_till_bound({"actions": [{"action_id": "x",
                                       "bogus": 1}]})


def test_period_days_absent_per_day_none():
    receipt = _audit(period_days=None)
    assert receipt.stats[
        "total_unapproved_capable_exposure_per_day"] is None


def test_breakdown_and_summary_and_alias():
    run = _run("clean_governed_ready")
    assert till_bound_breakdown(run)["total_actions"] == 1
    receipt = audit_run(run)
    result = summary(receipt)
    assert result["verdict"] == "READY"
    assert result["total_unapproved_capable_exposure"] == 80000.0
    assert receipt.to_dict()["verdict"] == "READY"


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios()) == 15
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "till_bound_receipt" for row in rows)
    verdicts = dict((row["scenario"], row["verdict"])
                    for row in rows)
    assert verdicts["clean_governed_ready"] == "READY"
    assert verdicts["policy_only_governed_block"] == "BLOCK"
    assert verdicts["empty_case_review"] == "REVIEW"
