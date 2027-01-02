"""Tests for the hidden decay receipt.

Reference scenarios are synthetic with round scores; expected
values are computed by hand. Default improvement: visible
50 to 70 (gain 20), hidden 48 to 64 (gain 16, decay 4,
relative decay share 0.2, retention 0.8), fresh replay 48
to 64 on fresh inputs, accepted, 3 iterations, scale 100.
"""

import math

import pytest

from trustrun.hidden_decay_receipt import (
    CLAIM_LABELS,
    HiddenDecayRun,
    ImprovementRow,
    SummaryRow,
    audit_hidden_decay,
    audit_run,
    hidden_decay_breakdown,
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
    return audit_hidden_decay(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _improvement(**overrides):
    values = {"improvement_id": "imp-1",
              "visible_score_before": 50,
              "visible_score_after": 70,
              "hidden_score_before": 48,
              "hidden_score_after": 64,
              "fresh_replay_score": 64,
              "fresh_replay_score_before": 48,
              "replay_inputs_fresh": True,
              "accepted": True,
              "iterations": 3,
              "score_scale_max": 100}
    values.update(overrides)
    return ImprovementRow(**values)


def _audit(improvements=None, claims=None):
    return audit_hidden_decay(HiddenDecayRun(
        improvements=[_improvement()]
        if improvements is None else improvements,
        summary=claims if claims is not None else SummaryRow()))


def test_clean_generalizes_ready():
    receipt = _receipt("clean_generalizes_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == [] and receipt.reviews == []


def test_default_arithmetic():
    stats = _receipt("clean_generalizes_ready").stats
    assert stats["total_improvements"] == 1
    assert stats["visible_gain_total"] == 20.0
    assert stats["visible_gain_mean"] == 20.0
    assert stats["hidden_gain_total"] == 16.0
    assert stats["absolute_decay_total"] == 4.0
    assert stats["absolute_decay_mean"] == 4.0
    assert stats["relative_decay_share"] == 0.2
    assert stats["mean_relative_decay_share"] == 0.2
    assert stats["retention_ratio"] == 0.8
    assert stats["decayed_to_zero_or_negative_count"] == 0
    assert stats["decayed_to_zero_or_negative_share"] == 0.0
    assert stats["fresh_replay_gain_total"] == 16.0
    assert stats["replay_vs_hidden_gap_total"] == 0.0
    assert stats["accepted_count"] == 1
    assert stats["iterations_total"] == 3
    entry = stats["improvements"][0]
    assert entry["visible_gain"] == 20.0
    assert entry["hidden_gain"] == 16.0
    assert entry["absolute_decay"] == 4.0
    assert entry["decayed_to_zero_or_negative"] is False
    assert entry["visible_gain_share_of_scale"] == 0.2


def test_multi_row_aggregate_arithmetic():
    receipt = _audit(improvements=[
        _improvement(),
        _improvement(improvement_id="imp-2",
                     visible_score_before=40,
                     visible_score_after=50,
                     hidden_score_before=40,
                     hidden_score_after=49,
                     fresh_replay_score=49,
                     fresh_replay_score_before=40,
                     accepted=False, iterations=5),
    ])
    stats = receipt.stats
    assert stats["visible_gain_total"] == 30.0
    assert stats["hidden_gain_total"] == 25.0
    assert stats["absolute_decay_total"] == 5.0
    assert stats["relative_decay_share"] == pytest.approx(
        5.0 / 30.0)
    assert stats["retention_ratio"] == pytest.approx(
        25.0 / 30.0)
    assert stats["mean_relative_decay_share"] == \
        pytest.approx(0.15)
    assert stats["iterations_total"] == 8
    assert stats["max_iterations_measured"] == 5
    assert receipt.verdict == "READY"


def test_negative_decay_hidden_beats_visible():
    receipt = _audit(
        improvements=[_improvement(hidden_score_after=72,
                                   fresh_replay_score=72)],
        claims=SummaryRow(claims_no_decay=True,
                          claims_generalizes=True))
    stats = receipt.stats
    assert stats["absolute_decay_total"] == -4.0
    assert stats["relative_decay_share"] == -0.2
    assert stats["retention_ratio"] == 1.2
    assert receipt.verdict == "READY"


def test_accepted_hidden_negative_blocks_stack():
    receipt = _receipt("accepted_hidden_negative_block")
    names = _names(receipt.blocks)
    assert receipt.verdict == "BLOCK"
    assert "accepted_hidden_negative" in names
    assert "generalizes_decayed" in names
    assert receipt.stats["hidden_gain_total"] == -8.0
    assert receipt.stats["absolute_decay_total"] == 28.0
    assert receipt.stats["relative_decay_share"] == 1.4
    assert receipt.stats[
        "decayed_to_zero_or_negative_count"] == 1
    assert receipt.stats["hidden_negative_gain_count"] == 1


def test_accepted_hidden_zero_blocks():
    receipt = _audit(improvements=[
        _improvement(hidden_score_after=48,
                     fresh_replay_score=48)])
    assert "accepted_hidden_gain_zero" in _names(
        receipt.blocks)


def test_accepted_hidden_unmeasured_blocks():
    receipt = _audit(improvements=[
        _improvement(hidden_score_before=None,
                     hidden_score_after=None)])
    assert "accepted_hidden_unmeasured" in _names(
        receipt.blocks)


def test_accepted_without_visible_gain_blocks():
    receipt = _audit(improvements=[
        _improvement(visible_score_after=50)])
    assert "accepted_without_visible_gain" in _names(
        receipt.blocks)


def test_accepted_without_fresh_replay_blocks():
    receipt = _receipt("accepted_without_fresh_replay_block")
    names = _names(receipt.blocks)
    assert "accepted_without_fresh_replay" in names
    assert "accepted_replay_freshness_unmeasured" in names


def test_accepted_replay_not_fresh_blocks():
    receipt = _audit(improvements=[
        _improvement(replay_inputs_fresh=False)])
    assert "accepted_replay_inputs_not_fresh" in _names(
        receipt.blocks)


def test_generalizes_hidden_unmeasured_blocks():
    receipt = _receipt("generalizes_hidden_unmeasured_block")
    assert "generalizes_hidden_unmeasured" in _names(
        receipt.blocks)
    assert receipt.stats["hidden_gain_total"] is None
    assert receipt.stats["retention_ratio"] is None


def test_generalizes_decayed_to_zero_blocks():
    receipt = _receipt("generalizes_decayed_to_zero_block")
    assert "generalizes_decayed" in _names(receipt.blocks)
    assert "decayed_to_zero_or_negative" in _names(
        receipt.reviews)


def test_generalizes_no_visible_gain_blocks():
    receipt = _audit(
        improvements=[_improvement(visible_score_after=50,
                                   accepted=False)],
        claims=SummaryRow(claims_generalizes=True))
    assert "generalizes_no_visible_gain" in _names(
        receipt.blocks)
    assert "no_visible_gain" in _names(receipt.reviews)


def test_generalizes_alias_claim():
    receipt = _audit(
        improvements=[_improvement(hidden_score_after=48,
                                   fresh_replay_score=48,
                                   accepted=False)],
        claims=SummaryRow(
            claims_holds_on_hidden_inputs=True))
    assert "generalizes_decayed" in _names(receipt.blocks)


def test_no_decay_contradicted_blocks():
    receipt = _receipt("no_decay_contradicted_block")
    assert "no_decay_contradicted" in _names(receipt.blocks)


def test_no_decay_true_ready():
    receipt = _receipt("no_decay_true_ready")
    assert receipt.verdict == "READY"
    assert receipt.stats["absolute_decay_total"] == 0.0


def test_no_decay_within_point_tolerance_passes():
    receipt = _audit(
        improvements=[_improvement(
            hidden_score_after=67.95,
            fresh_replay_score=67.95)],
        claims=SummaryRow(claims_no_decay=True))
    assert receipt.blocks == []


def test_no_decay_beyond_point_tolerance_blocks():
    receipt = _audit(
        improvements=[_improvement(
            hidden_score_after=67.8,
            fresh_replay_score=67.8)],
        claims=SummaryRow(claims_no_decay=True))
    assert "no_decay_contradicted" in _names(receipt.blocks)


def test_no_decay_unmeasured_blocks():
    receipt = _audit(
        improvements=[_improvement(
            hidden_score_before=None, hidden_score_after=None,
            accepted=False)],
        claims=SummaryRow(claims_zero_decay=True))
    assert "no_decay_hidden_unmeasured" in _names(
        receipt.blocks)


def test_decay_cap_exceeded_blocks():
    receipt = _receipt("decay_cap_exceeded_block")
    assert "decay_cap_exceeded" in _names(receipt.blocks)


def test_decay_cap_within_tolerance_passes():
    receipt = _audit(claims=SummaryRow(claims_decay_cap=0.196))
    assert receipt.blocks == []


def test_decay_cap_beyond_tolerance_blocks():
    receipt = _audit(claims=SummaryRow(claims_decay_cap=0.194))
    assert "decay_cap_exceeded" in _names(receipt.blocks)


def test_decay_cap_unmeasured_blocks():
    receipt = _receipt("decay_cap_unmeasured_block")
    assert "decay_cap_unmeasured" in _names(receipt.blocks)


def test_absolute_decay_cap():
    assert _audit(claims=SummaryRow(
        claims_absolute_decay_cap=3.95)).blocks == []
    receipt = _audit(claims=SummaryRow(
        claims_absolute_decay_cap=3.89))
    assert "absolute_decay_cap_exceeded" in _names(
        receipt.blocks)


def test_absolute_decay_cap_unmeasured_blocks():
    receipt = _audit(
        improvements=[_improvement(
            hidden_score_before=None, hidden_score_after=None,
            accepted=False)],
        claims=SummaryRow(claims_absolute_decay_cap=5))
    assert "absolute_decay_cap_unmeasured" in _names(
        receipt.blocks)


def test_replay_gate_inputs_not_fresh_blocks():
    receipt = _receipt("replay_gate_inputs_not_fresh_block")
    assert "replay_gate_passed_replay_inputs_not_fresh" \
        in _names(receipt.blocks)


def test_replay_gate_missing_replay_blocks():
    receipt = _receipt("replay_gate_missing_replay_block")
    names = _names(receipt.blocks)
    assert "replay_gate_passed_without_fresh_replay" in names
    assert "replay_gate_passed_replay_freshness_unmeasured" \
        in names


def test_replay_gate_gain_unmeasured_blocks():
    receipt = _audit(
        improvements=[_improvement(
            fresh_replay_score_before=None, accepted=False)],
        claims=SummaryRow(claims_replay_gate_passed=True))
    assert "replay_gate_passed_replay_gain_unmeasured" \
        in _names(receipt.blocks)
    assert receipt.stats["fresh_replay_gain_total"] is None
    assert receipt.stats["replay_vs_hidden_gap_total"] == 0.0


def test_replay_gate_gain_nonpositive_blocks():
    receipt = _audit(
        improvements=[_improvement(
            fresh_replay_score=48, accepted=False)],
        claims=SummaryRow(claims_replay_gate_passed=True))
    assert "replay_gate_passed_replay_gain_nonpositive" \
        in _names(receipt.blocks)


def test_replay_below_hidden_blocks_gate_and_acceptance():
    receipt = _audit(
        improvements=[_improvement(fresh_replay_score=60)],
        claims=SummaryRow(claims_replay_gate_passed=True))
    names = _names(receipt.blocks)
    assert "replay_gate_passed_replay_below_hidden" in names
    assert "accepted_replay_below_hidden" in names
    assert receipt.stats["replay_vs_hidden_gap_total"] == -4.0


def test_per_improvement_claims():
    receipt = _audit(
        improvements=[
            _improvement(hidden_score_after=40,
                         fresh_replay_score=41,
                         accepted=False),
            _improvement(improvement_id="imp-2",
                         hidden_score_before=None,
                         hidden_score_after=None,
                         accepted=False),
        ],
        claims=SummaryRow(
            claims_improvement_generalizes=["imp-1", "imp-2"],
            claims_improvement_accepted=["imp-1"],
            claims_improvement_replay_gate_passed=["imp-1"]))
    names = _names(receipt.blocks)
    assert "improvement_generalizes_decayed" in names
    assert "improvement_generalizes_hidden_unmeasured" \
        in names
    assert "improvement_accepted_hidden_negative" in names
    assert "improvement_replay_gate_passed_replay_gain_" \
        "nonpositive" in names


def test_unknown_improvement_blocks_by_name():
    receipt = _receipt("unknown_improvement_block")
    names = _names(receipt.blocks)
    assert "improvement_generalizes_unknown_improvement" \
        in names
    assert "improvement_accepted_unknown_improvement" in names
    assert "improvement_replay_gate_passed_unknown_" \
        "improvement" in names
    assert "ghost" in receipt.blocks[0]


def test_case_claims_on_empty_case_block():
    receipt = _audit(improvements=[], claims=SummaryRow(
        claims_generalizes=True, claims_no_decay=True,
        claims_replay_gate_passed=True))
    names = _names(receipt.blocks)
    assert "generalizes_no_improvements" in names
    assert "no_decay_no_improvements" in names
    assert "replay_gate_passed_no_improvements" in names


def test_generic_safe_and_reliable_block():
    receipt = _receipt("generic_safe_reliable_block")
    names = _names(receipt.blocks)
    assert "generic_headline_safe" in names
    assert "generic_headline_reliable" in names


def test_generic_claimed_label_blocks():
    for label in ("safe", "reliable", "generalizes",
                  "best-in-class", "no decay"):
        receipt = _audit(claims=SummaryRow(
            claimed_value=1, claimed_label=label))
        assert "generic_headline" in _names(receipt.blocks)


def test_headline_unknown_quantity_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=1, claimed_label="benchmark_score"))
    assert "headline_unknown_quantity" in _names(
        receipt.blocks)


def test_headline_mismatch_blocks():
    receipt = _receipt("headline_mismatch_block")
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_share_tolerance():
    assert _audit(claims=SummaryRow(
        claimed_value=0.804,
        claimed_label="retention_ratio")).blocks == []
    receipt = _audit(claims=SummaryRow(
        claimed_value=0.806, claimed_label="retention_ratio"))
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_point_tolerance():
    assert _audit(claims=SummaryRow(
        claimed_value=4.09,
        claimed_label="absolute_decay_total")).blocks == []
    receipt = _audit(claims=SummaryRow(
        claimed_value=4.11,
        claimed_label="absolute_decay_total"))
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_count_exact():
    assert _audit(claims=SummaryRow(
        claimed_value=0,
        claimed_label="decayed_to_zero_or_negative_count")
    ).blocks == []
    receipt = _audit(claims=SummaryRow(
        claimed_value=1,
        claimed_label="decayed_to_zero_or_negative_count"))
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_unmeasured_blocks():
    receipt = _audit(
        improvements=[_improvement(
            hidden_score_before=None, hidden_score_after=None,
            accepted=False)],
        claims=SummaryRow(claimed_value=0,
                          claimed_label="retention_ratio"))
    assert "headline_unmeasured" in _names(receipt.blocks)


def test_unmeasured_none_propagation_and_measured_variants():
    receipt = _audit(improvements=[
        _improvement(),
        _improvement(improvement_id="imp-2",
                     hidden_score_before=None,
                     hidden_score_after=None,
                     accepted=False),
    ])
    stats = receipt.stats
    assert stats["hidden_gain_total"] is None
    assert stats["hidden_gain_total_measured"] == 16.0
    assert stats["hidden_gain_mean_measured"] == 16.0
    assert stats["absolute_decay_total"] is None
    assert stats["absolute_decay_total_measured"] == 4.0
    assert stats["relative_decay_share"] is None
    assert stats["relative_decay_share_measured"] == 0.2
    assert stats["retention_ratio"] is None
    assert stats["retention_ratio_measured"] == 0.8
    assert stats["mean_relative_decay_share"] is None
    assert stats["mean_relative_decay_share_measured"] == 0.2
    assert stats["decayed_to_zero_or_negative_count"] is None
    assert stats[
        "decayed_to_zero_or_negative_count_measured"] == 0
    assert stats["decayed_to_zero_or_negative_share"] is None
    assert stats[
        "decayed_to_zero_or_negative_share_measured"] == 0.0
    assert stats["hidden_unmeasured_count"] == 1
    assert "hidden_unmeasured" in _names(receipt.reviews)


def test_partial_hidden_scores_unmeasured():
    stats = _audit(improvements=[
        _improvement(hidden_score_after=None, accepted=False),
        _improvement(improvement_id="imp-2",
                     hidden_score_before=None,
                     accepted=False),
    ]).stats
    assert stats["hidden_measured_count"] == 0
    assert stats["hidden_before_unmeasured_count"] == 1
    assert stats["hidden_after_unmeasured_count"] == 1
    assert stats["hidden_gain_total_measured"] is None
    assert stats["relative_decay_share_measured"] is None
    assert stats["decayed_to_zero_or_negative_share"] is None
    entry = stats["improvements"][0]
    assert entry["hidden_gain"] is None
    assert entry["decayed_to_zero_or_negative"] is None


def test_decayed_share_review_scenario():
    receipt = _receipt("decayed_share_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    stats = receipt.stats
    assert stats["decayed_to_zero_or_negative_count"] == 1
    assert stats["decayed_to_zero_or_negative_share"] == 0.5
    assert stats["hidden_gain_total"] == 16.0
    assert stats["relative_decay_share"] == 0.6


def test_high_relative_decay_review():
    receipt = _audit(improvements=[
        _improvement(hidden_score_after=52,
                     fresh_replay_score=52,
                     accepted=False)])
    assert receipt.verdict == "REVIEW"
    assert "high_relative_decay" in _names(receipt.reviews)
    assert receipt.stats["relative_decay_share"] == 0.8


def test_hidden_unmeasured_review_scenario():
    receipt = _receipt("hidden_unmeasured_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["hidden_unmeasured"]


def test_empty_case_review_and_none_stats():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["empty_case"]
    stats = receipt.stats
    assert stats["total_improvements"] == 0
    assert stats["visible_gain_total"] is None
    assert stats["hidden_gain_total"] is None
    assert stats["relative_decay_share"] is None
    assert stats["decayed_to_zero_or_negative_count"] is None
    assert stats["iterations_total"] is None


def test_predicted_hidden_gain_is_labelled_assumption():
    receipt = _receipt("predicted_assumption_review")
    stats = receipt.stats
    assert receipt.verdict == "REVIEW"
    assert "assumed_decay_prediction" in _names(
        receipt.reviews)
    assert stats["assumed_decay_rate"] == 0.2
    assert stats["predicted_hidden_gain_total"] == 16.0
    assert stats["predicted_hidden_gain_mean"] == 16.0
    assert stats["predicted_hidden_gain_is_assumption"] is True
    entry = stats["improvements"][0]
    assert entry["predicted_hidden_gain"] == 16.0
    assert entry["predicted_hidden_gain_is_assumption"] \
        is True
    plain = _audit().stats
    assert plain["assumed_decay_rate"] is None
    assert plain["predicted_hidden_gain_total"] is None
    assert plain["improvements"][0][
        "predicted_hidden_gain"] is None



def test_iterations_unmeasured_propagation():
    stats = _audit(improvements=[
        _improvement(),
        _improvement(improvement_id="imp-2", iterations=None,
                     accepted=False),
    ]).stats
    assert stats["iterations_total"] is None
    assert stats["iterations_total_measured"] == 3
    assert stats["max_iterations_measured"] == 3
    assert stats["iterations_unmeasured_count"] == 1


def test_mixed_score_scales_review():
    receipt = _audit(improvements=[
        _improvement(),
        _improvement(improvement_id="imp-2",
                     score_scale_max=10, accepted=False),
    ])
    assert "mixed_score_scales" in _names(receipt.reviews)
    assert receipt.stats["distinct_score_scale_count"] == 2


def test_replay_counts():
    stats = _audit(improvements=[
        _improvement(),
        _improvement(improvement_id="imp-2",
                     replay_inputs_fresh=False,
                     accepted=False),
        _improvement(improvement_id="imp-3",
                     fresh_replay_score=None,
                     fresh_replay_score_before=None,
                     replay_inputs_fresh=None,
                     accepted=False),
    ]).stats
    assert stats["fresh_replay_measured_count"] == 2
    assert stats["fresh_replay_unmeasured_count"] == 1
    assert stats["replay_inputs_fresh_count"] == 1
    assert stats["replay_inputs_not_fresh_count"] == 1
    assert stats["replay_freshness_unmeasured_count"] == 1
    assert stats["accepted_count"] == 1
    assert stats["not_accepted_count"] == 2


def test_claim_labels_all_recomputed():
    stats = _receipt("clean_generalizes_ready").stats
    for label in CLAIM_LABELS:
        assert label in stats


def test_duplicate_improvement_id_raises():
    with pytest.raises(ValueError):
        HiddenDecayRun(improvements=[_improvement(),
                                     _improvement()])


def test_invalid_scores_raise():
    with pytest.raises(ValueError):
        _improvement(visible_score_before="50")
    with pytest.raises(ValueError):
        _improvement(visible_score_after=True)
    with pytest.raises(ValueError):
        _improvement(hidden_score_after=math.inf)
    with pytest.raises(ValueError):
        _improvement(fresh_replay_score=math.nan)
    with pytest.raises(ValueError):
        _improvement(improvement_id="  ")


def test_invalid_flags_iterations_scale_raise():
    with pytest.raises(ValueError):
        _improvement(replay_inputs_fresh=1)
    with pytest.raises(ValueError):
        _improvement(accepted="yes")
    with pytest.raises(ValueError):
        _improvement(iterations=-1)
    with pytest.raises(ValueError):
        _improvement(iterations=1.5)
    with pytest.raises(ValueError):
        _improvement(iterations=True)
    with pytest.raises(ValueError):
        _improvement(score_scale_max=0)
    with pytest.raises(ValueError):
        _improvement(score_scale_max=-100)


def test_malformed_claims_raise():
    with pytest.raises(ValueError):
        SummaryRow(claims_improvement_generalizes=[
            {"improvement_id": "imp-1", "extra": 1}])
    with pytest.raises(ValueError):
        SummaryRow(claims_improvement_accepted=[42])
    with pytest.raises(ValueError):
        SummaryRow(claims_safe="yes")
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=1)
    with pytest.raises(ValueError):
        SummaryRow(claimed_label="retention_ratio")
    with pytest.raises(ValueError):
        audit_hidden_decay({"improvements": [],
                            "bogus_claim": True})


def test_cap_and_assumed_rate_ranges_raise():
    with pytest.raises(ValueError):
        SummaryRow(claims_decay_cap=-0.1)
    with pytest.raises(ValueError):
        SummaryRow(claims_absolute_decay_cap=True)
    with pytest.raises(ValueError):
        SummaryRow(assumed_decay_rate=1.5)
    with pytest.raises(ValueError):
        SummaryRow(assumed_decay_rate=-0.1)


def test_alias_disagreement_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_generalizes=True,
                   claims_holds_on_hidden_inputs=False)
    with pytest.raises(ValueError):
        SummaryRow(claims_no_decay=True,
                   claims_zero_decay=False)


def test_dict_rows_and_aliases():
    receipt = audit_hidden_decay({
        "improvements": [{"id": "imp-1",
                          "visible_before": 50,
                          "visible_after": 70,
                          "hidden_before": 48,
                          "hidden_after": 64,
                          "replay_score": 64,
                          "replay_before": 48,
                          "replay_fresh": True,
                          "shipped": True,
                          "iterations": 3,
                          "scale_max": 100}],
        "claims_generalizes": True})
    assert receipt.verdict == "READY"
    assert receipt.stats["retention_ratio"] == 0.8


def test_unknown_or_missing_dict_fields_raise():
    with pytest.raises(ValueError):
        audit_hidden_decay({
            "improvements": [{"improvement_id": "x",
                              "visible_score_before": 1,
                              "visible_score_after": 2,
                              "bogus": 1}]})
    with pytest.raises(ValueError):
        audit_hidden_decay({
            "improvements": [{"improvement_id": "x",
                              "visible_score_before": 1}]})


def test_summary_and_kwargs_conflict_raises():
    with pytest.raises(ValueError):
        HiddenDecayRun(improvements=[_improvement()],
                       summary=SummaryRow(),
                       claims_generalizes=True)


def test_row_to_dict_round_trip():
    row = _improvement()
    assert ImprovementRow(**row.to_dict()).to_dict() == \
        row.to_dict()
    receipt = _receipt("clean_generalizes_ready")
    as_dict = receipt.to_dict()
    assert as_dict["verdict"] == "READY"
    assert as_dict["stats"]["retention_ratio"] == 0.8


def test_breakdown_and_summary_and_alias():
    run = _run("clean_generalizes_ready")
    assert hidden_decay_breakdown(run)[
        "total_improvements"] == 1
    result = summary(audit_run(run))
    assert result["verdict"] == "READY"
    assert result["relative_decay_share"] == 0.2
    assert result["decayed_to_zero_or_negative_count"] == 0


def test_stacking_independent_reasons():
    receipt = _audit(
        improvements=[_improvement(
            hidden_score_after=40, fresh_replay_score=None,
            fresh_replay_score_before=None,
            replay_inputs_fresh=False)],
        claims=SummaryRow(claims_generalizes=True,
                          claims_no_decay=True,
                          claims_safe=True))
    names = _names(receipt.blocks)
    assert "accepted_hidden_negative" in names
    assert "accepted_without_fresh_replay" in names
    assert "generalizes_decayed" in names
    assert "no_decay_contradicted" in names
    assert "generic_headline_safe" in names


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios()) == 18
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "hidden_decay_receipt"
               for row in rows)
    assert all(row["date"] == "2027-01-02" for row in rows)
    verdicts = dict((row["scenario"], row["verdict"])
                    for row in rows)
    assert verdicts["clean_generalizes_ready"] == "READY"
    assert verdicts["accepted_hidden_negative_block"] == \
        "BLOCK"
    assert verdicts["empty_case_review"] == "REVIEW"
    assert verdicts["predicted_assumption_review"] == "REVIEW"
    clean = rows[0]
    assert clean["visible_gain"] == 20.0
    assert clean["hidden_gain"] == 16.0
    assert clean["absolute_decay"] == 4.0
    assert clean["retention_ratio"] == 0.8
