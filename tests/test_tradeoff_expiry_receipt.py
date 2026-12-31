"""Tests for the tradeoff expiry receipt.

Reference scenarios are synthetic with round
counts, as of 2026-12-30; expected values
below are computed by hand from those
counts. Four rows in most scenarios, so one
row is 1/4 of a four-row share.
"""

import pytest

from trustrun.tradeoff_expiry_receipt import (
    SummaryRow,
    TradeoffExpiryRun,
    TradeoffRow,
    audit_run,
    audit_tradeoff_expiry,
    labeled_rows,
    reference_scenarios,
    summary,
    tradeoff_breakdown,
    vendor_breakdown,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_tradeoff_expiry(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _row(vendor="vendor_a", acceptance_id="acc_a", **kwargs):
    defaults = {"owner": "owner_a",
                "next_step": "review diligence pack",
                "accepted_on": "2026-01-01",
                "expires_on": "2027-06-30",
                "diligence_complete": True,
                "diligence_completed_on": "2025-12-15",
                "onboarded_on": "2026-01-15"}
    defaults.update(kwargs)
    return TradeoffRow(vendor=vendor,
                       acceptance_id=acceptance_id, **defaults)


def _custom(rows=None, claims=None, **kwargs):
    return TradeoffExpiryRun(
        name="custom", as_of="2026-12-30",
        tradeoff_rows=[_row()] if rows is None else rows,
        summary=SummaryRow() if claims is None else claims,
        synthetic=True, **kwargs)


def test_clean_portfolio_ready():
    receipt = _receipt("clean_portfolio_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []
    assert receipt.as_of == "2026-12-30"
    stats = receipt.stats
    assert stats["row_count"] == 4
    assert stats["vendor_count"] == 4
    assert stats["active_count"] == 4
    assert stats["expired_but_still_active_count"] == 0
    assert stats["expired_but_still_active_share"] == 0.0
    assert stats["onboarded_before_diligence_share"] == 0.0
    assert stats["onboarded_timing_known_count"] == 4
    assert receipt.row_verdicts == {
        "acc_a": "READY", "acc_b": "READY",
        "acc_c": "READY", "acc_d": "READY"}


def test_clean_portfolio_undefined_quantities_are_none():
    stats = _receipt("clean_portfolio_ready").stats
    # No expired active row: mean and max
    # overdue days are undefined, not zero.
    assert stats["total_overdue_days"] == 0
    assert stats["mean_overdue_days"] is None
    assert stats["max_overdue_days"] is None
    # No renewed row and no fired trigger.
    assert stats["renewal_without_new_acceptance_share"] is None
    assert stats["reopened_share"] is None


def test_expired_but_still_active_blocks_with_overdue_days():
    receipt = _receipt("expired_but_still_active_blocks")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["expired_but_still_active"]
    stats = receipt.stats
    assert stats["expired_but_still_active_count"] == 1
    assert stats["expired_but_still_active_share"] == 0.25
    # Expired 2026-11-30, as of 2026-12-30.
    assert stats["total_overdue_days"] == 30
    assert stats["mean_overdue_days"] == 30.0
    assert stats["max_overdue_days"] == 30
    row = stats["rows"]["acc_a"]
    assert row["overdue_days"] == 30
    assert row["days_past_expiry"] == 30
    assert receipt.row_verdicts["acc_a"] == "BLOCK"
    assert receipt.row_verdicts["acc_b"] == "READY"


def test_all_fully_diligenced_claim_over_expired_blocks():
    receipt = _receipt("all_fully_diligenced_claim_over_expired")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "expired_but_still_active",
        "all_fully_diligenced_claim_over_expired_acceptance"]


def test_ai_policy_claim_over_unreopened_ai_trigger_blocks():
    receipt = _receipt(
        "ai_policy_enforced_over_unreopened_ai_trigger")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "unreopened_vendor_added_ai_trigger",
        "ai_policy_enforced_claim_over_unreopened_ai_trigger"]
    stats = receipt.stats
    assert stats["unreopened_trigger_counts"][
        "vendor_added_ai"] == 1
    assert stats["unreopened_trigger_share"] == 0.25


def test_renewal_on_expired_without_new_acceptance_blocks():
    receipt = _receipt(
        "renewal_on_expired_without_new_acceptance")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "renewal_on_expired_tradeoff_without_new_acceptance"]
    stats = receipt.stats
    assert stats["renewed_count"] == 1
    assert stats["renewal_without_new_acceptance_count"] == 1
    assert stats["renewal_without_new_acceptance_share"] == 1.0
    # Renewed is not active, so no expired-active
    # finding rides along.
    assert stats["expired_but_still_active_count"] == 0
    assert stats["active_count"] == 3


def test_onboarded_before_diligence_share_and_review():
    receipt = _receipt("onboarded_before_diligence_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "onboarded_before_diligence"]
    stats = receipt.stats
    assert stats["onboarded_before_diligence_count"] == 1
    assert stats["onboarded_timing_known_count"] == 4
    assert stats["onboarded_before_diligence_share"] == 0.25
    assert stats["rows"]["acc_a"][
        "onboarded_before_diligence"] is True
    assert stats["rows"]["acc_b"][
        "onboarded_before_diligence"] is False


def test_diligence_incomplete_past_expiry_trigger():
    receipt = _receipt(
        "diligence_incomplete_past_expiry_trigger")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "expired_but_still_active",
        "unreopened_diligence_incomplete_past_expiry_trigger"]
    stats = receipt.stats
    # Expired 2026-12-01, as of 2026-12-30.
    assert stats["rows"]["acc_a"]["overdue_days"] == 29
    assert stats["trigger_counts"][
        "diligence_incomplete_past_expiry"] == 1
    # Onboarded with diligence still incomplete
    # is onboarded-before-diligence by definition.
    assert stats["onboarded_before_diligence_share"] == 0.25
    assert stats["diligence_complete_share"] == 0.75


def test_compensating_control_lapsed_unreopened_blocks():
    receipt = _receipt("compensating_control_lapsed_unreopened")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "unreopened_compensating_control_lapsed_trigger"]
    assert receipt.row_verdicts["acc_c"] == "BLOCK"


def test_ai_incident_reopened_ready():
    receipt = _receipt("ai_incident_reopened_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["trigger_fired_row_count"] == 1
    assert stats["trigger_fired_share"] == 0.25
    assert stats["unreopened_trigger_row_count"] == 0
    assert stats["reopened_share"] == 1.0
    assert stats["rows"]["acc_b"]["triggers_fired"] == [
        "ai_incident"]
    assert stats["rows"]["acc_b"]["unreopened_triggers"] == []


def test_expiring_soon_reviews():
    receipt = _receipt("expiring_soon_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["expiring_soon"]
    # Expires 2027-01-09, ten days after as_of.
    assert receipt.stats["rows"]["acc_d"][
        "days_until_expiry"] == 10


def test_missing_owner_and_next_step_review():
    receipt = _receipt("missing_owner_and_next_step_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "missing_owner", "missing_next_step"]
    stats = receipt.stats
    assert stats["owner_coverage_share"] == 0.75
    assert stats["next_step_coverage_share"] == 0.75


def test_claimed_expired_share_mismatch_blocks():
    receipt = _receipt("claimed_expired_share_mismatch")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["headline_mismatch"]


def test_renewal_with_new_acceptance_ready():
    receipt = _receipt("renewal_with_new_acceptance_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["renewal_without_new_acceptance_share"] == 0.0
    assert stats["rows"]["acc_a"][
        "renewal_on_expired_without_new_acceptance"] is False


def test_closed_expired_row_ready():
    receipt = _receipt("closed_expired_row_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["closed_count"] == 1
    assert stats["active_count"] == 3
    assert stats["expired_count"] == 0
    # The trigger fired on record, but a closed
    # acceptance owes no reopening.
    assert stats["rows"]["acc_a"]["triggers_fired"] == [
        "vendor_added_ai"]
    assert stats["rows"]["acc_a"]["unreopened_triggers"] == []


def test_diligence_incomplete_not_yet_expired_reviews():
    receipt = _receipt(
        "diligence_incomplete_not_yet_expired_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "diligence_incomplete_active_acceptance"]
    stats = receipt.stats
    # No onboarding date on the incomplete row,
    # so the known-timing denominator is three.
    assert stats["onboarded_timing_known_count"] == 3
    assert stats["onboarded_before_diligence_share"] == 0.0


def test_empty_portfolio_blocks():
    receipt = audit_tradeoff_expiry(TradeoffExpiryRun(
        name="empty", synthetic=True))
    assert receipt.verdict == "BLOCK"
    assert "empty_portfolio" in _names(receipt.blocks)
    stats = receipt.stats
    assert stats["expired_but_still_active_share"] is None
    assert stats["diligence_complete_share"] is None
    assert stats["onboarded_before_diligence_share"] is None


def test_expiry_on_as_of_date_is_not_expired():
    receipt = audit_tradeoff_expiry(_custom(rows=[
        _row(expires_on="2026-12-30")]))
    row = receipt.stats["rows"]["acc_a"]
    assert row["is_expired"] is False
    assert row["overdue_days"] == 0
    assert row["days_until_expiry"] == 0
    # Expiring today is inside the warning window.
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["expiring_soon"]


def test_overdue_days_across_month_boundary():
    receipt = audit_tradeoff_expiry(_custom(rows=[
        _row(expires_on="2026-10-31")]))
    # Oct 31 to Dec 30 is 60 days.
    assert receipt.stats["rows"]["acc_a"]["overdue_days"] == 60
    assert receipt.stats["mean_overdue_days"] == 60.0


def test_as_of_override_recomputes_expiry():
    run = _run("expired_but_still_active_blocks")
    receipt = audit_tradeoff_expiry(run, as_of="2026-11-15")
    assert receipt.as_of == "2026-11-15"
    assert receipt.stats["expired_but_still_active_count"] == 0
    # Fifteen days before expiry: warning window.
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["expiring_soon"]


def test_multiple_expired_rows_mean_and_max():
    rows = [_row(acceptance_id="acc_a",
                 expires_on="2026-11-30"),
            _row(vendor="vendor_b", acceptance_id="acc_b",
                 expires_on="2026-12-20"),
            _row(vendor="vendor_c", acceptance_id="acc_c")]
    receipt = audit_tradeoff_expiry(_custom(rows=rows))
    stats = receipt.stats
    assert stats["expired_but_still_active_count"] == 2
    assert stats["total_overdue_days"] == 40
    assert stats["mean_overdue_days"] == 20.0
    assert stats["max_overdue_days"] == 30
    assert stats["expired_but_still_active_share"] == (
        pytest.approx(2.0 / 3.0))


def test_all_fully_diligenced_claim_over_incomplete_blocks():
    receipt = audit_tradeoff_expiry(_custom(
        rows=[_row(diligence_complete=False,
                   diligence_completed_on=None,
                   onboarded_on=None)],
        claims=SummaryRow(claims_all_fully_diligenced=True)))
    assert "all_fully_diligenced_claim_over_incomplete_" \
        "diligence" in _names(receipt.blocks)


def test_ai_policy_claim_with_reopened_trigger_passes():
    receipt = audit_tradeoff_expiry(_custom(
        rows=[_row(vendor_added_ai=True, reopened=True)],
        claims=SummaryRow(claims_ai_policy_enforced=True)))
    assert receipt.verdict == "READY"


def test_ai_incident_unreopened_blocks_by_name():
    receipt = audit_tradeoff_expiry(_custom(
        rows=[_row(ai_incident=True)]))
    assert _names(receipt.blocks) == [
        "unreopened_ai_incident_trigger"]


def test_trigger_on_renewed_row_still_owes_reopening():
    receipt = audit_tradeoff_expiry(_custom(rows=[
        _row(status="renewed", renewed=True,
             has_new_acceptance=True, vendor_added_ai=True)]))
    assert "unreopened_vendor_added_ai_trigger" in _names(
        receipt.blocks)


def test_onboarded_timing_unknown_is_none_not_zero():
    receipt = audit_tradeoff_expiry(_custom(rows=[
        _row(diligence_completed_on=None)]))
    stats = receipt.stats
    assert stats["rows"]["acc_a"][
        "onboarded_before_diligence"] is None
    assert stats["onboarded_timing_known_count"] == 0
    assert stats["onboarded_before_diligence_share"] is None
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "onboarded_timing_unknown"]


def test_onboarded_same_day_as_diligence_is_not_before():
    receipt = audit_tradeoff_expiry(_custom(rows=[
        _row(onboarded_on="2025-12-15")]))
    assert receipt.stats["rows"]["acc_a"][
        "onboarded_before_diligence"] is False
    assert receipt.verdict == "READY"


def test_no_onboarded_date_excluded_from_denominator():
    rows = [_row(onboarded_on=None),
            _row(vendor="vendor_b", acceptance_id="acc_b",
                 onboarded_on="2025-12-01")]
    receipt = audit_tradeoff_expiry(_custom(rows=rows))
    stats = receipt.stats
    assert stats["onboarded_timing_known_count"] == 1
    assert stats["onboarded_before_diligence_share"] == 1.0


def test_headline_without_measurement_blocks():
    receipt = audit_tradeoff_expiry(_custom(
        rows=[_row(diligence_completed_on=None)],
        claims=SummaryRow(
            claimed_rate=0.0,
            claimed_label="onboarded_before_diligence_share")))
    assert "headline_without_measurement" in _names(
        receipt.blocks)


def test_generic_headline_over_open_tradeoffs_blocks():
    receipt = audit_tradeoff_expiry(_custom(
        rows=[_row(expires_on="2026-11-30")],
        claims=SummaryRow(claimed_rate=1.0,
                          claimed_label="overall")))
    assert "generic_headline_over_open_tradeoffs" in _names(
        receipt.blocks)


def test_unlabelled_headline_reviews():
    receipt = audit_tradeoff_expiry(_custom(
        claims=SummaryRow(claimed_rate=0.0,
                          claimed_label="vibes")))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["unlabelled_headline"]


def test_claimed_share_within_rounding_passes():
    receipt = audit_tradeoff_expiry(_custom(
        claims=SummaryRow(
            claimed_rate=0.004,
            claimed_label="expired_active_share")))
    assert receipt.verdict == "READY"


def test_no_claims_summary_reviews():
    receipt = audit_tradeoff_expiry(TradeoffExpiryRun(
        name="no_summary", as_of="2026-12-30",
        tradeoff_rows=[_row()], synthetic=True))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_claims_summary"]


def test_duplicate_acceptance_id_blocks():
    receipt = audit_tradeoff_expiry(_custom(
        rows=[_row(), _row(vendor="vendor_b")]))
    assert receipt.verdict == "BLOCK"
    assert "duplicate_acceptance_id" in _names(receipt.blocks)
    assert receipt.stats["duplicate_acceptance_ids"] == ["acc_a"]


def test_duplicate_summary_reviews():
    receipt = audit_tradeoff_expiry(_custom(
        claims=[SummaryRow(), SummaryRow()]))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "duplicate_claims_summary"]


def test_reopened_without_trigger_reviews():
    receipt = audit_tradeoff_expiry(_custom(
        rows=[_row(reopened=True)]))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "reopened_without_trigger"]


def test_future_dated_row_reviews():
    receipt = audit_tradeoff_expiry(_custom(rows=[
        _row(accepted_on="2027-01-15",
             expires_on="2027-12-31",
             onboarded_on="2027-01-20")]))
    assert "future_dated_row" in _names(receipt.reviews)


def test_dict_rows_and_trigger_list_accepted():
    receipt = audit_tradeoff_expiry({
        "name": "dict_run", "as_of": "2026-12-30",
        "tradeoff_rows": [{
            "vendor": "vendor_a", "acceptance_id": "acc_a",
            "owner": "owner_a", "next_step": "review",
            "accepted_on": "2026-01-01",
            "expires_on": "2027-06-30",
            "diligence_complete": True,
            "diligence_completed_on": "2025-12-15",
            "onboarded_on": "2026-01-15",
            "triggers": ["vendor-added-ai"]}],
        "summary": {"claims_ai_policy_enforced": True},
        "synthetic": True})
    assert receipt.verdict == "BLOCK"
    assert "unreopened_vendor_added_ai_trigger" in _names(
        receipt.blocks)


def test_list_of_rows_accepted():
    receipt = audit_run([_row()])
    # No summary row, so claims are undeclared.
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_claims_summary"]


def test_breakdowns_and_summary():
    run = _run("expired_but_still_active_blocks")
    breakdown = tradeoff_breakdown(run)
    assert breakdown["acc_a"]["verdict"] == "BLOCK"
    assert breakdown["acc_a"]["overdue_days"] == 30
    vendors = vendor_breakdown(run)
    assert vendors["vendor_a"][
        "expired_but_still_active_count"] == 1
    text = summary(audit_tradeoff_expiry(run))
    assert "expired_but_still_active_blocks: BLOCK" in text
    assert "expired-active 1" in text


def test_receipt_to_dict_carries_prior_art():
    receipt = _receipt("clean_portfolio_ready")
    as_dict = receipt.to_dict()
    assert as_dict["verdict"] == "READY"
    names = [entry["name"] for entry in as_dict["prior_art"]]
    assert "Aravo From Risk to Trust" in names
    assert "SecPortal exception management" in names
    assert receipt["name"] == "clean_portfolio_ready"
    assert "onboarded_before_diligence_share" in (
        receipt.stats["denominators"])


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios())
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "tradeoff_expiry_receipt"
               for row in rows)
    by_name = dict((row["scenario"], row) for row in rows)
    clean = by_name["clean_portfolio_ready"]
    assert clean["verdict"] == "READY"
    assert clean["mean_overdue_days"] is None
    expired = by_name["expired_but_still_active_blocks"]
    assert expired["verdict"] == "BLOCK"
    assert expired["total_overdue_days"] == 30
    assert expired["acceptances"]["acc_a"]["overdue_days"] == 30


def test_validation_rejects_bad_rows():
    with pytest.raises(ValueError):
        _row(vendor="")
    with pytest.raises(ValueError):
        _row(expires_on="30-11-2026")
    with pytest.raises(ValueError):
        _row(expires_on="2026-02-30")
    with pytest.raises(ValueError):
        _row(accepted_on="2027-01-01",
             expires_on="2026-01-01")
    with pytest.raises(ValueError):
        _row(status="expired")
    with pytest.raises(ValueError):
        _row(diligence_complete="yes")
    with pytest.raises(ValueError):
        _row(diligence_complete=False)
    with pytest.raises(ValueError):
        SummaryRow(claimed_rate=float("inf"))
    with pytest.raises(ValueError):
        SummaryRow(claims_ai_policy_enforced=1)
    with pytest.raises(ValueError):
        TradeoffExpiryRun(as_of="2026/12/30")
    with pytest.raises(ValueError):
        audit_tradeoff_expiry(42)


def test_derived_trigger_cannot_be_supplied():
    with pytest.raises(ValueError):
        audit_tradeoff_expiry([{
            "vendor": "vendor_a", "acceptance_id": "acc_a",
            "accepted_on": "2026-01-01",
            "expires_on": "2027-06-30",
            "triggers": ["diligence_incomplete_past_expiry"]}])
    with pytest.raises(ValueError):
        audit_tradeoff_expiry([{
            "vendor": "vendor_a", "acceptance_id": "acc_a",
            "accepted_on": "2026-01-01",
            "expires_on": "2027-06-30",
            "triggers": ["meteor_strike"]}])


def test_status_normalised():
    row = _row(status="Active")
    assert row.status == "active"
