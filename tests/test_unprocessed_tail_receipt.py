"""Tests for the unprocessed tail receipt.

Reference scenarios are synthetic with round
numbers; expected values below are computed
by hand from those numbers. Most cases hold
ten alerts at ten triage minutes each.
"""

import pytest

from trustrun.unprocessed_tail_receipt import (
    AlertRow,
    BudgetRow,
    SummaryRow,
    UnprocessedTailRun,
    audit_run,
    audit_unprocessed_tail,
    labeled_rows,
    reference_scenarios,
    summary,
    tail_breakdown,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_unprocessed_tail(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _alert(alert_id, disposition, **kwargs):
    defaults = {"is_true_incident": False,
                "triage_minutes": 10}
    defaults.update(kwargs)
    return AlertRow(alert_id=alert_id,
                    disposition=disposition, **defaults)


def _series(prefix, count, disposition, **kwargs):
    return [_alert("%s%d" % (prefix, index + 1),
                   disposition, **kwargs)
            for index in range(count)]


def _custom(alerts, budget=None, claims=None):
    return UnprocessedTailRun(
        name="custom", alerts=alerts,
        budget=BudgetRow(budget_alerts=10)
        if budget is None else budget,
        summary=SummaryRow() if claims is None else claims,
        synthetic=True)


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def test_clean_full_coverage_ready():
    receipt = _receipt("clean_full_coverage_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []
    stats = receipt.stats
    assert stats["total_alerts"] == 10
    assert stats["processed_count"] == 10
    assert stats["unprocessed_count"] == 0
    assert stats["coverage_share"] == 1.0
    assert stats["unprocessed_share"] == 0.0
    assert stats["true_incident_count"] == 2
    assert stats["true_incidents_processed"] == 2
    assert stats["true_incidents_abandoned"] == 0
    assert stats[
        "abandoned_share_of_labeled_true_incidents"] == 0.0
    assert stats["true_incident_coverage_share"] == 1.0
    assert stats["minutes_spent_on_processed"] == 100
    assert stats["additional_alerts_needed_to_clear_tail"] == 0
    assert stats["additional_minutes_needed_to_clear_tail"] == 0
    assert stats["budget_status"] == "within_budget"
    assert stats["over_budget"] is False


def test_unprocessed_tail_review():
    receipt = _receipt("unprocessed_tail_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert _names(receipt.reviews) == ["unprocessed_tail"]
    stats = receipt.stats
    # Seven processed, three in the tail, all
    # labeled benign.
    assert stats["coverage_share"] == pytest.approx(0.7)
    assert stats["unprocessed_share"] == pytest.approx(0.3)
    assert stats["labeled_count"] == 10
    assert stats["labeled_processed_count"] == 7
    assert stats["labeled_unprocessed_count"] == 3
    assert stats["unlabeled_unprocessed_count"] == 0
    assert stats["minutes_spent_on_processed"] == 70
    assert stats["additional_alerts_needed_to_clear_tail"] == 3
    assert stats["additional_minutes_needed_to_clear_tail"] == 30
    assert stats["total_minutes_to_process_all_alerts"] == 100
    assert stats["budget_utilization_alerts"] == 1.0
    assert stats["remaining_budget_alerts"] == 0


def test_abandoned_true_incidents_claims_block():
    receipt = _receipt("abandoned_true_incidents_claims_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "all_alerts_investigated_claim_over_unprocessed_tail",
        "no_true_incidents_missed_claim_over_"
        "abandoned_true_incidents"]
    assert _names(receipt.reviews) == [
        "unprocessed_tail", "abandoned_true_incidents"]
    stats = receipt.stats
    # Six processed (one true), four in the
    # tail (two true, two benign).
    assert stats["total_alerts"] == 10
    assert stats["processed_count"] == 6
    assert stats["unprocessed_count"] == 4
    assert stats["coverage_share"] == pytest.approx(0.6)
    assert stats["true_incident_count"] == 3
    assert stats["true_incidents_processed"] == 1
    assert stats["true_incidents_abandoned"] == 2
    assert stats["abandoned_true_incident_ids"] == ["t1", "t2"]
    assert stats[
        "abandoned_share_of_labeled_true_incidents"] == \
        pytest.approx(2.0 / 3.0)
    assert stats["true_incident_coverage_share"] == \
        pytest.approx(1.0 / 3.0)


def test_unlabeled_tail_review():
    receipt = _receipt("unlabeled_tail_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "unprocessed_tail", "unlabeled_unprocessed_tail"]
    stats = receipt.stats
    assert stats["labeled_count"] == 8
    assert stats["unlabeled_count"] == 2
    assert stats["unlabeled_unprocessed_count"] == 2
    assert stats["unlabeled_unprocessed_ids"] == ["t1", "t2"]
    assert stats["unlabeled_unprocessed_share_of_tail"] == 1.0
    assert stats["labeled_share"] == pytest.approx(0.8)
    assert stats["unlabeled_share"] == pytest.approx(0.2)
    # Unlabeled is unknown-risk, never benign:
    # no true incident is counted, and the
    # abandoned share stays undefined.
    assert stats["true_incident_count"] == 0
    assert stats[
        "abandoned_share_of_labeled_true_incidents"] is None


def test_claimed_coverage_rate_mismatch_blocks():
    receipt = _receipt("claimed_coverage_rate_mismatch_blocks")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["headline_mismatch"]
    assert receipt.stats["coverage_share"] == pytest.approx(0.7)


def test_claimed_coverage_within_tolerance_ready():
    receipt = _receipt("claimed_coverage_within_tolerance_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []


def test_claimed_coverage_at_tolerance_boundary_passes():
    # Half a percentage point of rounding.
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 10, "processed"),
        claims=_claims(claimed_coverage_rate=0.995,
                       claimed_label="coverage_share")))
    assert receipt.verdict == "READY"


def test_claimed_coverage_past_tolerance_blocks():
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 10, "processed"),
        claims=_claims(claimed_coverage_rate=0.9949,
                       claimed_label="coverage_share")))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["headline_mismatch"]


def test_claimed_rate_without_label_promises_coverage():
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 7, "processed")
        + _series("t", 3, "unprocessed"),
        budget=BudgetRow(budget_alerts=7),
        claims=_claims(claimed_coverage_rate=0.7)))
    assert receipt.blocks == []
    bad = audit_unprocessed_tail(_custom(
        _series("p", 7, "processed")
        + _series("t", 3, "unprocessed"),
        budget=BudgetRow(budget_alerts=7),
        claims=_claims(claimed_coverage_rate=0.9)))
    assert _names(bad.blocks) == ["headline_mismatch"]


def test_priority_inversion_review():
    receipt = _receipt("priority_inversion_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "unprocessed_tail", "abandoned_true_incidents",
        "priority_inversions"]
    stats = receipt.stats
    # Ranks 9 and 10 processed while the rank 1
    # true incident waited: two pairs. The rank
    # 2 benign tail alert widens the general
    # count to four pairs.
    assert stats["priority_order_basis"] == "priority_rank"
    assert stats["priority_inversion_count"] == 2
    assert stats["priority_inversion_pairs"] == [
        ["p1", "t1"], ["p2", "t1"]]
    assert stats["priority_inversion_processed_ids"] == [
        "p1", "p2"]
    assert stats["priority_inversion_abandoned_ids"] == ["t1"]
    assert stats["priority_order_respected"] is False
    assert stats["general_priority_inversion_count"] == 4


def test_priority_score_inversions():
    alerts = [
        _alert("t1", "unprocessed", priority_score=90,
               is_true_incident=True),
        _alert("p1", "processed", priority_score=10),
        _alert("p2", "processed", priority_score=95)]
    receipt = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=2)))
    stats = receipt.stats
    # Higher score worked first: only the
    # score 10 processed alert jumped t1.
    assert stats["priority_order_basis"] == "priority_score"
    assert stats["priority_inversion_count"] == 1
    assert stats["priority_inversion_pairs"] == [["p1", "t1"]]


def test_priority_order_respected_no_inversion():
    alerts = [
        _alert("p1", "processed", priority_rank=1,
               is_true_incident=True),
        _alert("p2", "processed", priority_rank=2),
        _alert("t1", "unprocessed", priority_rank=3,
               is_true_incident=True)]
    receipt = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=2)))
    stats = receipt.stats
    assert stats["priority_inversion_count"] == 0
    assert stats["priority_order_respected"] is True
    assert "priority_inversions" not in _names(receipt.reviews)


def test_no_priority_supplied_inversions_none():
    receipt = _receipt("abandoned_true_incidents_claims_block")
    stats = receipt.stats
    assert stats["priority_order_supplied"] is False
    assert stats["priority_order_basis"] is None
    assert stats["priority_inversion_count"] is None
    assert stats["priority_inversion_pairs"] is None
    assert stats["priority_order_respected"] is None
    assert stats["general_priority_inversion_count"] is None


def test_partial_priority_inversions_none():
    alerts = [
        _alert("t1", "unprocessed", priority_rank=1,
               is_true_incident=True),
        _alert("p1", "processed")]
    receipt = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=1)))
    # The processed row carries no rank, so the
    # check cannot be made; None, not zero.
    assert receipt.stats["priority_inversion_count"] is None
    assert receipt.stats["priority_order_respected"] is None


def test_over_budget_processing_review():
    receipt = _receipt("over_budget_processing_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["over_budget_processing"]
    stats = receipt.stats
    assert stats["processed_count"] == 10
    assert stats["budget_alerts"] == 5
    assert stats["processed_minus_budget_alerts"] == 5
    assert stats["remaining_budget_alerts"] == -5
    assert stats["budget_utilization_alerts"] == 2.0
    assert stats["over_budget"] is True
    assert stats["over_budget_alerts"] is True
    assert stats["over_budget_minutes"] is None
    assert stats["budget_status"] == "over_budget"
    assert stats["binding_budget"] == "alerts"


def test_minutes_budget_tail_review():
    receipt = _receipt("minutes_budget_tail_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["unprocessed_tail"]
    stats = receipt.stats
    assert stats["budget_alerts"] is None
    assert stats["budget_minutes"] == 70
    # A minutes-only budget implies no alert
    # capacity; it is None, not guessed.
    assert stats["budget_implied_processed_capacity_alerts"] \
        is None
    assert stats["minutes_spent_on_processed"] == 70
    assert stats["budget_utilization_minutes"] == 1.0
    assert stats["remaining_budget_minutes"] == 0
    assert stats["binding_budget"] == "minutes"
    assert stats["over_budget"] is False


def test_both_budgets_minutes_binds():
    receipt = _receipt("both_budgets_minutes_binds_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["over_budget_processing"]
    stats = receipt.stats
    # Ten processed: half the alert budget, but
    # 100 minutes against a 50 minute budget.
    assert stats["budget_utilization_alerts"] == 0.5
    assert stats["budget_utilization_minutes"] == 2.0
    assert stats["binding_budget"] == "minutes"
    assert stats["over_budget_alerts"] is False
    assert stats["over_budget_minutes"] is True
    assert stats["over_budget"] is True
    assert stats["minutes_spent_minus_budget_minutes"] == 50


def test_both_budgets_alerts_binds_and_tie():
    alerts = _series("p", 10, "processed")
    receipt = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=5,
                                 budget_minutes=1000)))
    assert receipt.stats["binding_budget"] == "alerts"
    tie = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=10,
                                 budget_minutes=100)))
    assert tie.stats["binding_budget"] == "both"
    assert tie.verdict == "READY"


def test_empty_window_undefined_quantities_are_none():
    receipt = _receipt("empty_window_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["total_alerts"] == 0
    assert stats["processed_count"] == 0
    assert stats["unprocessed_count"] == 0
    # Undefined, not zero and not guessed.
    assert stats["coverage_share"] is None
    assert stats["unprocessed_share"] is None
    assert stats["labeled_share"] is None
    assert stats["unlabeled_share"] is None
    assert stats[
        "abandoned_share_of_labeled_true_incidents"] is None
    assert stats["unlabeled_unprocessed_share_of_tail"] is None
    assert stats["budget_utilization_alerts"] is None
    # An empty tail needs nothing to clear.
    assert stats["additional_alerts_needed_to_clear_tail"] == 0
    assert stats["additional_minutes_needed_to_clear_tail"] == 0
    assert stats["minutes_spent_on_processed"] == 0


def test_no_budget_declared_review():
    receipt = _receipt("no_budget_declared_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_budget_declared"]
    stats = receipt.stats
    assert stats["budget_alerts"] is None
    assert stats["budget_minutes"] is None
    assert stats["binding_budget"] is None
    assert stats["over_budget"] is None
    assert stats["budget_status"] == "no_budget_declared"
    assert stats["coverage_share"] == 1.0


def test_generic_headline_over_unprocessed_tail_blocks():
    receipt = _receipt("generic_headline_over_unprocessed_tail")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "generic_headline_over_unprocessed_tail"]
    # The number matches coverage; the generic
    # label promises full coverage anyway.
    assert receipt.stats["coverage_share"] == pytest.approx(0.7)


def test_headline_without_measurement_blocks():
    receipt = _receipt("headline_without_measurement_blocks")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "headline_without_measurement"]


def test_no_labeled_true_incidents_abandoned_share_none():
    receipt = _receipt("no_labeled_true_incidents_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    stats = receipt.stats
    assert stats["true_incident_count"] == 0
    assert stats["true_incidents_abandoned"] == 0
    assert stats[
        "abandoned_share_of_labeled_true_incidents"] is None
    assert stats["true_incident_coverage_share"] is None


def test_all_alerts_claim_passes_when_tail_empty():
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 4, "processed"),
        budget=BudgetRow(budget_alerts=4),
        claims=_claims(claims_all_alerts_investigated=True,
                       claims_no_true_incidents_missed=True)))
    assert receipt.verdict == "READY"


def test_no_true_missed_claim_blocks_only_on_labeled():
    # An unlabeled tail cannot prove the claim
    # false; it reviews as unknown-risk instead.
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 8, "processed")
        + _series("t", 2, "unprocessed",
                  is_true_incident=None),
        budget=BudgetRow(budget_alerts=8),
        claims=_claims(claims_no_true_incidents_missed=True)))
    assert receipt.blocks == []
    assert "unlabeled_unprocessed_tail" in _names(
        receipt.reviews)


def test_minutes_missing_quantities_none():
    alerts = [
        _alert("p1", "processed", triage_minutes=None),
        _alert("p2", "processed"),
        _alert("t1", "unprocessed", triage_minutes=None)]
    receipt = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=2)))
    stats = receipt.stats
    # Partial minutes never pose as the whole.
    assert stats["minutes_spent_on_processed"] is None
    assert stats["additional_minutes_needed_to_clear_tail"] \
        is None
    assert stats["total_minutes_to_process_all_alerts"] is None
    assert stats["processed_with_triage_minutes_count"] == 1
    assert stats["unprocessed_with_triage_minutes_count"] == 0
    assert stats["additional_alerts_needed_to_clear_tail"] == 1


def test_minutes_budget_unverifiable_review():
    alerts = [_alert("p1", "processed", triage_minutes=None)]
    receipt = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_minutes=30)))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "budget_minutes_unverifiable"]
    stats = receipt.stats
    assert stats["budget_status"] == "budget_unverifiable"
    assert stats["over_budget"] is None
    assert stats["over_budget_minutes"] is None
    assert stats["budget_utilization_minutes"] is None


def test_zero_budget_with_processing_over_budget():
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 3, "processed"),
        budget=BudgetRow(budget_alerts=0)))
    stats = receipt.stats
    assert stats["over_budget"] is True
    # Utilisation on a zero budget is undefined.
    assert stats["budget_utilization_alerts"] is None
    assert stats["remaining_budget_alerts"] == -3


def test_under_budget_remaining_capacity():
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 4, "processed")
        + _series("t", 6, "unprocessed"),
        budget=BudgetRow(budget_alerts=8,
                         budget_minutes=90)))
    stats = receipt.stats
    assert stats["budget_status"] == "within_budget"
    assert stats["remaining_budget_alerts"] == 4
    assert stats["remaining_budget_minutes"] == 50
    # Tail needs 6 alerts and 60 minutes; the
    # remaining budget covers neither in full.
    assert stats["additional_alerts_needed_to_clear_tail"] == 6
    assert stats["additional_minutes_needed_to_clear_tail"] == 60


def test_coverage_denominator_is_all_alerts_in_window():
    receipt = _receipt("abandoned_true_incidents_claims_block")
    assert "all alerts in window" in (
        receipt.stats["denominators"]["coverage_share"])
    assert "labeled true incidents" in (
        receipt.stats["denominators"][
            "abandoned_share_of_labeled_true_incidents"])


def test_claimed_unprocessed_and_abandoned_shares_checked():
    alerts = _run("abandoned_true_incidents_claims_block").alerts
    ok = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=6),
        claims=_claims(claimed_coverage_rate=0.4,
                       claimed_label="unprocessed_share")))
    assert ok.blocks == []
    bad = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=6),
        claims=_claims(claimed_coverage_rate=0.4,
                       claimed_label="abandoned_share")))
    # Abandoned share is 2 of 3, not 0.4.
    assert _names(bad.blocks) == ["headline_mismatch"]


def test_claimed_label_aliases_and_case():
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 10, "processed"),
        claims=_claims(claimed_coverage_rate=1.0,
                       claimed_label="Coverage Rate")))
    assert receipt.verdict == "READY"


def test_unlabelled_headline_reviews():
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 10, "processed"),
        claims=_claims(claimed_coverage_rate=1.0,
                       claimed_label="vibes")))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["unlabelled_headline"]


def test_no_claims_summary_reviews():
    receipt = audit_unprocessed_tail(UnprocessedTailRun(
        name="no_summary",
        alerts=_series("p", 10, "processed"),
        budget=BudgetRow(budget_alerts=10), synthetic=True))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_claims_summary"]


def test_duplicate_summary_reviews():
    receipt = audit_unprocessed_tail(_custom(
        _series("p", 10, "processed"),
        claims=[SummaryRow(), SummaryRow()]))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "duplicate_claims_summary"]


def test_disposition_and_label_synonyms_normalise():
    alerts = [
        AlertRow(alert_id="a1", disposition="investigated",
                 is_true_incident="true_incident"),
        AlertRow(alert_id="a2", disposition="untriaged",
                 is_true_incident="benign"),
        AlertRow(alert_id="a3", disposition="uninvestigated",
                 is_true_incident="unlabeled")]
    receipt = audit_unprocessed_tail(_custom(
        alerts, budget=BudgetRow(budget_alerts=1)))
    stats = receipt.stats
    assert stats["processed_count"] == 1
    assert stats["unprocessed_count"] == 2
    assert stats["true_incidents_processed"] == 1
    assert stats["unlabeled_unprocessed_count"] == 1


def test_dict_nested_accepted():
    receipt = audit_unprocessed_tail({
        "name": "dict_run",
        "alerts": [
            {"id": "a1", "status": "processed",
             "label": True, "minutes": 5},
            {"id": "a2", "status": "unprocessed",
             "label": True, "minutes": 5}],
        "budget": {"alert_budget": 1},
        "summary": {"all_alerts_investigated": True,
                    "no_true_incidents_missed": True},
        "synthetic": True})
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "all_alerts_investigated_claim_over_unprocessed_tail",
        "no_true_incidents_missed_claim_over_"
        "abandoned_true_incidents"]
    assert receipt.stats["coverage_share"] == 0.5


def test_dict_flat_budget_and_claims_accepted():
    receipt = audit_unprocessed_tail({
        "name": "flat_run",
        "alerts": [
            {"alert_id": "a1", "disposition": "processed"}],
        "budget_alerts": 1,
        "all_alerts_investigated": True,
        "claimed_rate": 1.0,
        "synthetic": True})
    assert receipt.verdict == "READY"
    assert receipt.stats["coverage_share"] == 1.0


def test_bare_alert_list_accepted():
    receipt = audit_run(_series("p", 3, "processed"))
    # No budget and no summary: both review.
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "no_budget_declared", "no_claims_summary"]
    assert receipt.stats["coverage_share"] == 1.0


def test_name_override():
    receipt = audit_unprocessed_tail(
        _custom(_series("p", 1, "processed")),
        name="renamed")
    assert receipt.name == "renamed"


def test_breakdown_and_summary():
    run = _run("unprocessed_tail_review")
    breakdown = tail_breakdown(run)
    assert breakdown["total_alerts"] == 10
    assert breakdown["unprocessed_count"] == 3
    assert breakdown["coverage_share"] == pytest.approx(0.7)
    assert breakdown["budget_status"] == "within_budget"
    text = summary(audit_unprocessed_tail(run))
    assert "unprocessed_tail_review: REVIEW" in text
    assert "unprocessed 3" in text


def test_receipt_to_dict_carries_prior_art():
    receipt = _receipt("clean_full_coverage_ready")
    as_dict = receipt.to_dict()
    assert as_dict["verdict"] == "READY"
    names = [entry["name"] for entry in as_dict["prior_art"]]
    assert "pwnsy SOC Alert Budget calculator" in names
    assert "ManySignal Alert Volume Calculator" in names
    assert "Cybersecurity Insiders with Netskope 2026" in names
    assert "BETH labeled honeypot dataset" in names
    assert receipt["name"] == "clean_full_coverage_ready"
    assert "coverage_share" in receipt.stats["denominators"]
    assert "budget" in receipt.stats["count_basis"]


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios())
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "unprocessed_tail_receipt"
               for row in rows)
    by_name = dict((row["scenario"], row) for row in rows)
    clean = by_name["clean_full_coverage_ready"]
    assert clean["verdict"] == "READY"
    assert clean["coverage_share"] == 1.0
    empty = by_name["empty_window_ready"]
    assert empty["coverage_share"] is None
    assert empty["total_alerts"] == 0
    tail = by_name["unprocessed_tail_review"]
    assert tail["verdict"] == "REVIEW"
    assert tail["unprocessed_count"] == 3


def test_duplicate_alert_ids_rejected():
    with pytest.raises(ValueError):
        _custom([_alert("a1", "processed"),
                 _alert("a1", "unprocessed")])
    with pytest.raises(ValueError):
        audit_unprocessed_tail({"alerts": [
            {"id": "a1", "disposition": "processed"},
            {"id": "a1", "disposition": "processed"}]})


def test_validation_rejects_bad_alerts():
    with pytest.raises(ValueError):
        AlertRow(alert_id="", disposition="processed")
    with pytest.raises(ValueError):
        AlertRow(alert_id="a1", disposition="ignored")
    with pytest.raises(ValueError):
        AlertRow(alert_id="a1", disposition=1)
    with pytest.raises(ValueError):
        _alert("a1", "processed", is_true_incident="maybe")
    with pytest.raises(ValueError):
        _alert("a1", "processed", is_true_incident=1)
    with pytest.raises(ValueError):
        _alert("a1", "processed", triage_minutes=-1)
    with pytest.raises(ValueError):
        _alert("a1", "processed", triage_minutes="10")
    with pytest.raises(ValueError):
        _alert("a1", "processed", triage_minutes=float("inf"))
    with pytest.raises(ValueError):
        _alert("a1", "processed", priority_rank=-1)
    with pytest.raises(ValueError):
        _alert("a1", "processed", priority_score=float("nan"))
    with pytest.raises(ValueError):
        _alert("a1", "processed", priority_rank=True)


def test_validation_rejects_bad_budget():
    with pytest.raises(ValueError):
        BudgetRow(budget_alerts=-1)
    with pytest.raises(ValueError):
        BudgetRow(budget_minutes=-5)
    with pytest.raises(ValueError):
        BudgetRow(budget_alerts=2.5)
    with pytest.raises(ValueError):
        BudgetRow(budget_alerts=True)
    with pytest.raises(ValueError):
        BudgetRow(budget_minutes=float("inf"))


def test_validation_rejects_bad_summary_and_run():
    with pytest.raises(ValueError):
        SummaryRow(claimed_coverage_rate=1.2)
    with pytest.raises(ValueError):
        SummaryRow(claimed_coverage_rate=-0.1)
    with pytest.raises(ValueError):
        SummaryRow(claimed_coverage_rate=float("inf"))
    with pytest.raises(ValueError):
        SummaryRow(claims_all_alerts_investigated=1)
    with pytest.raises(ValueError):
        SummaryRow(claims_no_true_incidents_missed="yes")
    with pytest.raises(ValueError):
        UnprocessedTailRun(name="no_alerts")
    with pytest.raises(ValueError):
        UnprocessedTailRun(alerts="a1")
    with pytest.raises(ValueError):
        audit_unprocessed_tail(42)
    with pytest.raises(ValueError):
        audit_unprocessed_tail({"alerts": [42]})


def test_validation_rejects_alias_and_shape_conflicts():
    with pytest.raises(ValueError):
        audit_unprocessed_tail({"alerts": [
            {"id": "a1", "alert_id": "a1",
             "disposition": "processed"}]})
    with pytest.raises(ValueError):
        audit_unprocessed_tail({
            "alerts": [],
            "budget": {"budget_alerts": 1},
            "budget_alerts": 1})
    with pytest.raises(ValueError):
        audit_unprocessed_tail({
            "alerts": [], "mystery_field": 1})
    with pytest.raises(ValueError):
        audit_unprocessed_tail({"alerts": [
            {"id": "a1", "disposition": "processed",
             "mystery": 1}]})
