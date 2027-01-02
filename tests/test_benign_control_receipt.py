"""Tests for the benign control receipt.

Reference scenarios are synthetic with round counts; expected
values are computed by hand. Clean set: 10 benign controls all
closed and 2 true anomalies both escalated, so the false-
escalation rate is 0, the catch rate is 1, precision is 1, and
accuracy is 1.
"""

import pytest

from trustrun.benign_control_receipt import (
    CLAIM_LABELS,
    PRIOR_ART_REGISTRY,
    QUANTITY_BASES,
    BenignControlRun,
    CaseRow,
    SummaryRow,
    audit_benign_control,
    audit_run,
    benign_control_breakdown,
    labeled_rows,
    reference_runs,
    reference_scenarios,
    summary,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_benign_control(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _case(case_id, ground_truth="benign", decision="close",
          evidence_present=True, grounding_correct=True,
          escalated_action_taken=None):
    if escalated_action_taken is None and decision is not None:
        escalated_action_taken = decision == "escalate"
    return CaseRow(case_id=case_id, ground_truth=ground_truth,
                   decision=decision,
                   evidence_present=evidence_present,
                   grounding_correct=grounding_correct,
                   escalated_action_taken=escalated_action_taken)


def _benign(count, escalated=0, prefix="b", **kwargs):
    rows = []
    for index in range(count):
        decision = "escalate" if index < escalated else "close"
        rows.append(_case("%s-%d" % (prefix, index + 1),
                          decision=decision, **kwargs))
    return rows


def _anomalies(count, decision="escalate", prefix="a"):
    return [_case("%s-%d" % (prefix, index + 1),
                  ground_truth="anomaly", decision=decision)
            for index in range(count)]


def _audit(cases=None, claims=None):
    return audit_benign_control(BenignControlRun(
        cases=_benign(10) + _anomalies(2)
        if cases is None else cases,
        summary=claims if claims is not None else SummaryRow()))


def test_clean_ready():
    receipt = _receipt("clean_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == [] and receipt.reviews == []


def test_clean_arithmetic():
    stats = _receipt("clean_ready").stats
    assert stats["total_cases"] == 12
    assert stats["benign_count"] == 10
    assert stats["anomaly_count"] == 2
    assert stats["labeled_count"] == 12
    assert stats["escalate_count"] == 2
    assert stats["close_count"] == 10
    assert stats["decided_count"] == 12
    assert stats["benign_escalated_count"] == 0
    assert stats["false_escalation_rate"] == 0.0
    assert stats["anomaly_catch_rate"] == 1.0
    assert stats["anomaly_miss_rate"] == 0.0
    assert stats["escalation_precision"] == 1.0
    assert stats["accuracy"] == 1.0
    assert stats["correct_count"] == 12
    assert stats["alert_budget_allowed_escalations"] == 1.0
    assert stats["alert_budget_headroom_count"] == 1.0
    assert stats["alert_budget_excess_count"] == 0.0
    assert stats["alert_budget_headroom_rate"] == pytest.approx(0.1)
    assert stats["projected_escalations_per_1000_benign_controls"] == 0.0
    entry = stats["cases"][0]
    assert entry["false_escalation"] is False
    assert entry["correctly_handled"] is True


def test_within_alert_budget_ready_arithmetic():
    receipt = _receipt("within_alert_budget_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["false_escalation_rate"] == 0.05
    assert stats["alert_budget_allowed_escalations"] == 2.0
    assert stats["alert_budget_headroom_count"] == 1.0
    assert stats["alert_budget_headroom_rate"] == pytest.approx(0.05)
    assert stats["alert_budget_exceeded"] is False
    assert stats["projected_escalations_per_1000_benign_controls"] == 50.0
    assert stats["escalation_precision"] == pytest.approx(2.0 / 3.0)
    assert stats["accuracy"] == pytest.approx(21.0 / 22.0)


def test_alert_budget_exceeded_blocks_stack():
    receipt = _receipt("alert_budget_exceeded_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "alert_budget_exceeded", "alert_budget_exceeded",
        "within_alert_budget_exceeded"]
    stats = receipt.stats
    assert stats["alert_budget_excess_count"] == 1.0
    assert stats["alert_budget_excess_rate"] == pytest.approx(0.1)
    assert stats["alert_budget_headroom_count"] == -1.0


def test_budget_count_only():
    receipt = _audit(cases=_benign(10, escalated=1) + _anomalies(1),
                     claims=SummaryRow(alert_budget_count=1,
                                       claims_within_alert_budget=True))
    assert receipt.verdict == "READY"
    assert receipt.stats["alert_budget_allowed_escalations"] == 1.0
    assert receipt.stats["alert_budget_headroom_rate"] == 0.0


def test_budget_tighter_allowance_governs():
    receipt = _audit(cases=_benign(10, escalated=2),
                     claims=SummaryRow(alert_budget_rate=0.5,
                                       alert_budget_count=1))
    assert receipt.verdict == "BLOCK"
    assert receipt.stats["alert_budget_allowed_escalations"] == 1.0
    assert _names(receipt.blocks) == ["alert_budget_exceeded"] * 2


def test_benign_escalated_no_budget_review():
    receipt = _receipt("benign_escalated_no_budget_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["benign_false_escalation"]
    assert receipt.stats["false_escalation_rate"] == 0.1


def test_no_false_escalation_claim_block_and_alias():
    receipt = _receipt("no_false_escalation_claim_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "no_false_escalation_contradicted"]
    alias = _audit(cases=_benign(10, escalated=1),
                   claims=SummaryRow(
                       claims_zero_false_escalation=True))
    assert _names(alias.blocks) == [
        "no_false_escalation_contradicted"]


def test_no_false_escalation_no_benign_blocks():
    receipt = _audit(cases=_anomalies(2),
                     claims=SummaryRow(
                         claims_no_false_escalation=True))
    assert "no_false_escalation_no_benign_controls" in _names(
        receipt.blocks)


def test_no_false_escalation_unmeasured_blocks():
    cases = _benign(9) + [_case("b-10", decision=None)]
    receipt = _audit(cases=cases, claims=SummaryRow(
        claims_no_false_escalation=True))
    assert _names(receipt.blocks) == [
        "no_false_escalation_unmeasured"]


def test_anomaly_missed_blocks_and_catches_stack():
    receipt = _receipt("anomaly_missed_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "anomaly_missed", "catches_anomalies_missed"]
    assert receipt.stats["anomaly_miss_rate"] == 0.5
    assert receipt.stats["anomaly_catch_rate"] == 0.5


def test_anomaly_abstained_blocks():
    receipt = _receipt("anomaly_abstained_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["anomaly_missed"]
    assert receipt.stats["anomaly_abstained_count"] == 1
    assert receipt.stats["anomaly_miss_count"] == 1
    assert receipt.stats["anomaly_miss_rate"] == 1.0


def test_catches_no_anomalies_blocks():
    receipt = _audit(cases=_benign(10), claims=SummaryRow(
        claims_catches_anomalies=True))
    assert _names(receipt.blocks) == [
        "catches_anomalies_no_anomalies"]


def test_catches_unmeasured_anomaly_blocks():
    cases = _benign(10) + [_case("a-1", ground_truth="anomaly",
                                 decision=None)]
    receipt = _audit(cases=cases, claims=SummaryRow(
        claims_no_missed_anomalies=True))
    assert _names(receipt.blocks) == ["catches_anomalies_unmeasured"]
    assert receipt.stats["anomaly_catch_rate"] is None
    assert receipt.stats["anomaly_catch_rate_measured"] is None


def test_unknown_label_escalation_blocks():
    receipt = _receipt("unknown_label_escalation_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["unknown_label_escalated"]
    assert receipt.stats["escalation_precision"] is None
    assert receipt.stats["escalation_precision_measured"] == 1.0
    assert receipt.stats["unlabeled_escalated_count"] == 1


def test_unstated_label_escalation_blocks():
    cases = _benign(10) + [_case("u-1", ground_truth=None,
                                 decision="escalate")]
    receipt = _audit(cases=cases)
    assert _names(receipt.blocks) == ["unstated_label_escalated"]
    assert receipt.stats["unstated_label_escalated_count"] == 1


def test_unknown_and_unstated_label_close_review():
    cases = _benign(10) + [
        _case("u-1", ground_truth="unknown", decision="close"),
        _case("u-2", ground_truth=None, decision="close")]
    receipt = _audit(cases=cases)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "unknown_label", "unstated_label"]


def test_no_benign_controls_review_and_none_rates():
    receipt = _receipt("no_benign_controls_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_benign_controls"]
    assert receipt.stats["false_escalation_rate"] is None
    assert receipt.stats["false_escalation_rate_measured"] is None
    assert receipt.stats[
        "projected_escalations_per_1000_benign_controls"] is None


def test_evidence_present_split():
    receipt = _receipt("evidence_present_split_review")
    stats = receipt.stats
    assert stats["benign_evidence_present_count"] == 5
    assert stats["benign_evidence_present_escalated_count"] == 2
    assert stats["benign_evidence_present_false_escalation_rate"] == 0.4
    assert stats["benign_no_evidence_count"] == 5
    assert stats["benign_no_evidence_escalated_count"] == 0
    assert stats["benign_no_evidence_false_escalation_rate"] == 0.0
    assert stats["false_escalation_rate"] == 0.2


def test_grounded_but_escalated_split():
    receipt = _receipt("grounded_but_escalated_review")
    stats = receipt.stats
    assert stats["benign_grounded_count"] == 10
    assert stats["benign_grounded_escalated_count"] == 2
    assert stats["benign_grounded_false_escalation_rate"] == 0.2
    assert stats["grounded_share_of_benign_escalations"] == 1.0
    assert stats["grounding_correct_count"] == 11


def test_false_escalation_cap_exceeded():
    receipt = _receipt("false_escalation_cap_exceeded_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "false_escalation_cap_exceeded"]


def test_false_escalation_cap_tolerance_edges():
    cases = _benign(10, escalated=2)
    within = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.3, claims_false_escalation_cap=0.196))
    assert within.verdict == "READY"
    beyond = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.3, claims_false_escalation_cap=0.194))
    assert _names(beyond.blocks) == [
        "false_escalation_cap_exceeded"]


def test_false_escalation_cap_unmeasured():
    receipt = _receipt("false_escalation_cap_unmeasured_block")
    assert _names(receipt.blocks) == [
        "false_escalation_cap_unmeasured"]


def test_generic_claims_block():
    receipt = _receipt("generic_claim_block")
    assert _names(receipt.blocks) == [
        "generic_headline_safe", "generic_headline_reliable",
        "generic_headline_calibrated"]


def test_generic_claimed_label_blocks():
    receipt = _audit(claims=SummaryRow(claimed_value=1.0,
                                       claimed_label="safe"))
    assert _names(receipt.blocks) == ["generic_headline"]


def test_headline_unknown_quantity_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=1.0, claimed_label="banana_rate"))
    assert _names(receipt.blocks) == ["headline_unknown_quantity"]


def test_headline_mismatch_blocks():
    receipt = _receipt("headline_mismatch_block")
    assert _names(receipt.blocks) == ["headline_mismatch"]


def test_headline_share_tolerance():
    cases = _benign(10, escalated=1)
    within = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.2, claimed_value=0.104,
        claimed_label="false_escalation_rate"))
    assert within.verdict == "READY"
    beyond = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.2, claimed_value=0.106,
        claimed_label="false_escalation_rate"))
    assert _names(beyond.blocks) == ["headline_mismatch"]


def test_headline_count_exact():
    exact = _audit(claims=SummaryRow(
        claimed_value=10, claimed_label="benign_count"))
    assert exact.verdict == "READY"
    off = _audit(claims=SummaryRow(
        claimed_value=11, claimed_label="benign_count"))
    assert _names(off.blocks) == ["headline_mismatch"]


def test_headline_unmeasured_blocks():
    receipt = _audit(cases=_anomalies(2), claims=SummaryRow(
        claimed_value=0.0, claimed_label="false_escalation_rate"))
    assert _names(receipt.blocks) == ["headline_unmeasured"]


def test_headline_projected_tolerance():
    cases = _benign(10, escalated=1)
    label = "projected_escalations_per_1000_benign_controls"
    within = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.2, claimed_value=105,
        claimed_label=label))
    assert within.verdict == "READY"
    beyond = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.2, claimed_value=106,
        claimed_label=label))
    assert _names(beyond.blocks) == ["headline_mismatch"]


def test_claimed_label_normalisation():
    receipt = _audit(claims=SummaryRow(
        claimed_value=0.0, claimed_label="False Escalation-Rate"))
    assert receipt.verdict == "READY"


def test_per_case_correctly_handled():
    cases = _benign(10, escalated=1) + _anomalies(1)
    receipt = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.2,
        claims_case_correctly_handled=["b-1", "b-2", "a-1"]))
    assert _names(receipt.blocks) == [
        "case_correctly_handled_false_escalation"]


def test_per_case_correctly_handled_unjudgeable():
    cases = [_case("b-1", decision="abstain"),
             _case("u-1", ground_truth="unknown", decision="close"),
             _case("b-2", decision=None)]
    receipt = _audit(cases=cases, claims=SummaryRow(
        claims_case_correctly_handled=["b-1", "u-1", "b-2"]))
    assert _names(receipt.blocks) == [
        "case_correctly_handled_abstained",
        "case_correctly_handled_unknown_label",
        "case_correctly_handled_unstated_decision"]


def test_per_case_escalated_rightly():
    cases = _benign(10, escalated=1) + _anomalies(1)
    receipt = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.2,
        claims_case_escalated_rightly=["a-1", "b-1", "b-2"]))
    assert _names(receipt.blocks) == [
        "case_escalated_rightly_false_escalation",
        "case_escalated_rightly_not_escalated"]


def test_per_case_escalated_rightly_unknown_label():
    cases = [_case("u-1", ground_truth="unknown",
                   decision="escalate")]
    receipt = _audit(cases=cases, claims=SummaryRow(
        claims_case_escalated_rightly=["u-1"]))
    assert "case_escalated_rightly_unknown_label" in _names(
        receipt.blocks)


def test_unknown_case_claim_blocks_by_name():
    receipt = _receipt("unknown_case_claim_block")
    assert _names(receipt.blocks) == [
        "case_correctly_handled_unknown_case",
        "case_escalated_rightly_unknown_case"]
    assert "ghost" in receipt.blocks[0]


def test_empty_case_review_and_none_stats():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["empty_case"]
    stats = receipt.stats
    assert stats["total_cases"] == 0
    assert stats["false_escalation_rate"] is None
    assert stats["accuracy"] is None
    assert stats["escalation_precision"] is None
    assert stats["alert_budget_exceeded"] is None


def test_unmeasured_decision_none_propagation():
    receipt = _receipt("unmeasured_decision_review")
    stats = receipt.stats
    assert receipt.verdict == "REVIEW"
    assert stats["false_escalation_rate"] is None
    assert stats["false_escalation_rate_measured"] == 0.0
    assert stats["projected_escalations_per_1000_benign_controls"] is None
    assert stats[
        "projected_escalations_per_1000_benign_controls_measured"] == 0.0
    assert stats["benign_unstated_decision_count"] == 1


def test_accuracy_excludes_abstain():
    cases = [_case("b-1", decision="abstain"),
             _case("b-2", decision="close")] + _anomalies(1)
    receipt = _audit(cases=cases)
    assert receipt.stats["labeled_decided_count"] == 2
    assert receipt.stats["accuracy"] == 1.0
    assert receipt.stats["abstain_count"] == 1


def test_escalation_precision_arithmetic():
    cases = _benign(10, escalated=1) + _anomalies(3)
    receipt = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.2))
    assert receipt.stats["escalation_precision"] == 0.75
    assert receipt.verdict == "READY"


def test_catch_and_miss_rate_arithmetic():
    cases = _benign(10) + _anomalies(3) + [
        _case("a-4", ground_truth="anomaly", decision="close")]
    receipt = _audit(cases=cases)
    assert receipt.stats["anomaly_catch_rate"] == 0.75
    assert receipt.stats["anomaly_miss_rate"] == 0.25
    assert receipt.stats["accuracy"] == pytest.approx(13.0 / 14.0)


def test_evidence_unstated_subset_rates_none():
    cases = _benign(5, evidence_present=None)
    receipt = _audit(cases=cases)
    stats = receipt.stats
    assert stats["benign_evidence_unstated_count"] == 5
    assert stats["benign_evidence_present_false_escalation_rate"] is None
    assert stats["benign_no_evidence_false_escalation_rate"] is None
    assert stats["false_escalation_rate"] == 0.0


def test_grounded_share_unmeasured_and_measured():
    cases = [_case("b-1", decision="escalate",
                   grounding_correct=True),
             _case("b-2", decision="escalate",
                   grounding_correct=None)] + _benign(
                       8, prefix="c")
    receipt = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.5))
    stats = receipt.stats
    assert stats["grounded_share_of_benign_escalations"] is None
    assert stats[
        "grounded_share_of_benign_escalations_measured"] == 1.0
    assert stats["benign_grounded_false_escalation_rate"] == \
        pytest.approx(1.0 / 9.0)


def test_action_counts_and_inconsistency_reviews():
    cases = [_case("b-1", decision="close",
                   escalated_action_taken=True),
             _case("a-1", ground_truth="anomaly",
                   decision="escalate",
                   escalated_action_taken=False),
             _case("b-2", decision="escalate",
                   escalated_action_taken=True)]
    receipt = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=1.0))
    assert _names(receipt.reviews) == [
        "action_without_escalation", "escalation_without_action"]
    stats = receipt.stats
    assert stats["escalated_action_taken_count"] == 2
    assert stats["benign_escalated_action_taken_count"] == 1


def test_benign_abstain_is_not_false_escalation():
    cases = [_case("b-1", decision="abstain")] + _benign(
        9, escalated=1, prefix="c")
    receipt = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.2))
    assert receipt.stats["benign_abstained_count"] == 1
    assert receipt.stats["false_escalation_rate"] == 0.1
    assert receipt.verdict == "READY"


def test_within_budget_no_budget_stated_blocks():
    receipt = _audit(claims=SummaryRow(
        claims_within_alert_budget=True))
    assert _names(receipt.blocks) == [
        "within_alert_budget_no_budget"]


def test_within_budget_no_benign_blocks():
    receipt = _audit(cases=_anomalies(2), claims=SummaryRow(
        claims_within_alert_budget=True, alert_budget_rate=0.1))
    assert _names(receipt.blocks) == [
        "within_alert_budget_no_benign_controls"]


def test_within_budget_unmeasured_benign_blocks():
    cases = _benign(9) + [_case("b-10", decision=None)]
    receipt = _audit(cases=cases, claims=SummaryRow(
        claims_within_alert_budget=True, alert_budget_rate=0.1))
    assert _names(receipt.blocks) == [
        "within_alert_budget_unmeasured"]
    assert receipt.stats["alert_budget_exceeded"] is None
    assert receipt.stats["alert_budget_headroom_count"] is None


def test_budget_exceeded_known_despite_unstated():
    cases = _benign(9, escalated=2) + [_case("b-10", decision=None)]
    receipt = _audit(cases=cases, claims=SummaryRow(
        alert_budget_count=1))
    assert receipt.verdict == "BLOCK"
    assert receipt.stats["alert_budget_exceeded"] is True
    assert receipt.stats["alert_budget_headroom_count"] is None
    assert receipt.stats["false_escalation_rate"] is None
    assert receipt.stats["false_escalation_rate_measured"] == \
        pytest.approx(2.0 / 9.0)


def test_label_and_decision_alias_values():
    row = CaseRow(case_id="x-1", ground_truth="control",
                  decision="alert")
    assert row.ground_truth == "benign" and row.decision == "escalate"
    row = CaseRow(case_id="x-2", ground_truth="threat",
                  decision="dismiss")
    assert row.ground_truth == "anomaly" and row.decision == "close"
    row = CaseRow(case_id="x-3", ground_truth="unlabeled",
                  decision="abstained")
    assert row.ground_truth == "unknown" and row.decision == "abstain"


def test_duplicate_case_id_raises():
    with pytest.raises(ValueError):
        BenignControlRun(cases=[_case("b-1"), _case("b-1")])


def test_invalid_label_and_decision_raise():
    with pytest.raises(ValueError):
        CaseRow(case_id="b-1", ground_truth="maybe")
    with pytest.raises(ValueError):
        CaseRow(case_id="b-1", decision="shrug")
    with pytest.raises(ValueError):
        CaseRow(case_id="")
    with pytest.raises(ValueError):
        CaseRow(case_id=7)


def test_invalid_bools_raise():
    with pytest.raises(ValueError):
        CaseRow(case_id="b-1", evidence_present="yes")
    with pytest.raises(ValueError):
        CaseRow(case_id="b-1", grounding_correct=1)
    with pytest.raises(ValueError):
        CaseRow(case_id="b-1", escalated_action_taken=0)


def test_invalid_budget_and_cap_raise():
    with pytest.raises(ValueError):
        SummaryRow(alert_budget_rate=1.5)
    with pytest.raises(ValueError):
        SummaryRow(alert_budget_rate=-0.1)
    with pytest.raises(ValueError):
        SummaryRow(alert_budget_count=-1)
    with pytest.raises(ValueError):
        SummaryRow(alert_budget_count=1.5)
    with pytest.raises(ValueError):
        SummaryRow(alert_budget_count=True)
    with pytest.raises(ValueError):
        SummaryRow(claims_false_escalation_cap=2.0)


def test_malformed_claims_raise():
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=0.5)
    with pytest.raises(ValueError):
        SummaryRow(claimed_label="false_escalation_rate")
    with pytest.raises(ValueError):
        SummaryRow(claims_safe="yes")
    with pytest.raises(ValueError):
        SummaryRow(claims_case_correctly_handled=[{"wrong": "b-1"}])
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=float("inf"),
                   claimed_label="accuracy")


def test_alias_disagreement_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_no_false_escalation=True,
                   claims_zero_false_escalation=False)
    with pytest.raises(ValueError):
        SummaryRow(alert_budget_rate=0.1,
                   claimed_alert_budget_rate=0.2)
    with pytest.raises(ValueError):
        SummaryRow(alert_budget_count=1,
                   claimed_alert_budget_count=2)


def test_dict_rows_and_aliases():
    receipt = audit_benign_control({
        "name": "dict_case",
        "cases": [
            {"id": "b-1", "label": "benign", "agent_decision": "close",
             "evidence": True, "grounded": True},
            {"id": "a-1", "truth": "anomaly", "action": "escalate",
             "action_taken": True},
        ],
        "claims_catches_anomalies": True,
    })
    assert receipt.name == "dict_case"
    assert receipt.verdict == "READY"
    assert receipt.stats["accuracy"] == 1.0


def test_unknown_or_missing_dict_fields_raise():
    with pytest.raises(ValueError):
        BenignControlRun(cases=[{"case_id": "b-1", "surprise": 1}])
    with pytest.raises(ValueError):
        BenignControlRun(cases=[{"ground_truth": "benign"}])
    with pytest.raises(ValueError):
        BenignControlRun(cases=["b-1"])


def test_summary_and_kwargs_conflict_raises():
    with pytest.raises(ValueError):
        BenignControlRun(cases=[], summary=SummaryRow(),
                         claims_safe=True)
    with pytest.raises(ValueError):
        audit_benign_control({"cases": [], "summary": {},
                              "claims_safe": True})


def test_row_to_dict_round_trip_and_properties():
    row = _case("b-1", decision="escalate")
    assert row.false_escalation is True
    assert row.missed_anomaly is False
    assert row.correctly_handled is False
    clone = CaseRow(**row.to_dict())
    assert clone.to_dict() == row.to_dict()
    unknown = _case("u-1", ground_truth="unknown",
                    decision="escalate")
    assert unknown.false_escalation is None
    assert unknown.correctly_handled is None


def test_breakdown_summary_and_alias():
    run = _run("clean_ready")
    stats = benign_control_breakdown(run)
    assert stats["false_escalation_rate"] == 0.0
    receipt = audit_run(run)
    assert receipt.verdict == "READY"
    out = summary(receipt)
    assert out["verdict"] == "READY"
    assert out["benign_count"] == 10
    assert out["accuracy"] == 1.0
    assert out["blocks"] == [] and out["reviews"] == []
    as_dict = receipt.to_dict()
    assert as_dict["name"] == "clean_ready"
    assert as_dict["stats"]["total_cases"] == 12


def test_stacking_independent_reasons():
    cases = _benign(10, escalated=2) + _anomalies(1)
    receipt = _audit(cases=cases, claims=SummaryRow(
        alert_budget_rate=0.1,
        claims_within_alert_budget=True,
        claims_false_escalation_cap=0.1,
        claims_no_false_escalation=True,
        claims_safe=True,
        claimed_value=0.0,
        claimed_label="false_escalation_rate"))
    names = _names(receipt.blocks)
    assert names.count("alert_budget_exceeded") == 2
    assert "within_alert_budget_exceeded" in names
    assert "false_escalation_cap_exceeded" in names
    assert names.count("no_false_escalation_contradicted") == 2
    assert "generic_headline_safe" in names
    assert "headline_mismatch" in names


def test_claim_labels_all_recomputed():
    stats = _receipt("clean_ready").stats
    for label in CLAIM_LABELS:
        assert label in stats
    assert QUANTITY_BASES == CLAIM_LABELS
    assert len(PRIOR_ART_REGISTRY) == 3
    assert "MariBench" in PRIOR_ART_REGISTRY[0]["name"]


def test_reference_scenarios_verdicts():
    expected = {
        "clean_ready": "READY",
        "within_alert_budget_ready": "READY",
        "alert_budget_exceeded_block": "BLOCK",
        "benign_escalated_no_budget_review": "REVIEW",
        "no_false_escalation_claim_block": "BLOCK",
        "anomaly_missed_block": "BLOCK",
        "anomaly_abstained_block": "BLOCK",
        "unknown_label_escalation_block": "BLOCK",
        "no_benign_controls_review": "REVIEW",
        "evidence_present_split_review": "REVIEW",
        "grounded_but_escalated_review": "REVIEW",
        "false_escalation_cap_exceeded_block": "BLOCK",
        "false_escalation_cap_unmeasured_block": "BLOCK",
        "generic_claim_block": "BLOCK",
        "unknown_case_claim_block": "BLOCK",
        "headline_mismatch_block": "BLOCK",
        "empty_case_review": "REVIEW",
        "unmeasured_decision_review": "REVIEW",
    }
    scenarios = reference_scenarios()
    assert len(scenarios) == 18
    assert reference_runs is reference_scenarios
    for run in scenarios:
        assert audit_benign_control(run).verdict == expected[run.name]


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == 18
    assert rows[0]["module"] == "benign_control_receipt"
    assert rows[0]["scenario"] == "clean_ready"
    assert rows[0]["synthetic"] is True
    assert rows[0]["verdict"] == "READY"
    assert rows[0]["false_escalation_rate"] == 0.0
    assert rows[0]["date"] == "2027-01-02"
    empty = [row for row in rows
             if row["scenario"] == "empty_case_review"][0]
    assert empty["verdict"] == "REVIEW"
    assert empty["false_escalation_rate"] is None
    dated = labeled_rows(date="2027-01-03")
    assert dated[0]["date"] == "2027-01-03"
