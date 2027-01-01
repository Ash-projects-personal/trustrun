"""Tests for the top-ten reliability receipt.

Reference scenarios are synthetic with round
numbers; expected values below are computed
by hand from those numbers. Most cases hold
twenty models scoring 0.95 down by 0.01 with
0.001 standard errors, so every adjacent gap
is 0.01 and every pair separates.
"""

import math

import pytest

from trustrun.top_ten_reliability_receipt import (
    ModelRow,
    SummaryRow,
    TopTenReliabilityRun,
    audit_run,
    audit_top_ten_reliability,
    labeled_rows,
    reference_scenarios,
    summary,
    top_ten_breakdown,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_top_ten_reliability(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _field(count=20, standard_error=0.001):
    return [ModelRow(model_id="m%02d" % (index + 1),
                     score=round(0.95 - 0.01 * index, 6),
                     standard_error=standard_error)
            for index in range(count)]


def _custom(models, claims=None, **kwargs):
    defaults = {"g_top_ten": 0.95, "phi_top_ten": 0.94}
    defaults.update(kwargs)
    return TopTenReliabilityRun(
        name="custom", models=models,
        summary=SummaryRow() if claims is None else claims,
        synthetic=True, **defaults)


def test_clean_top_ten_ready():
    receipt = _receipt("clean_top_ten_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []
    stats = receipt.stats
    assert stats["total_models"] == 20
    assert stats["top_ten_count"] == 10
    assert stats["top_ten_model_ids"] == [
        "m%02d" % (index + 1) for index in range(10)]
    assert stats["leader_id"] == "m01"
    assert stats["runner_up_id"] == "m02"
    assert stats["leader_score"] == pytest.approx(0.95)
    assert stats["leader_margin"] == pytest.approx(0.01)
    assert stats["leader_distinguishable_from_runner_up"] \
        is True
    # Leader 0.95, tenth 0.86, eleventh 0.85.
    assert stats["top_ten_spread"] == pytest.approx(0.09)
    assert stats["tenth_model_id"] == "m10"
    assert stats["eleventh_model_id"] == "m11"
    assert stats["cutoff_gap"] == pytest.approx(0.01)
    assert stats["cutoff_distinguishable"] is True
    assert stats["adjacent_pair_count"] == 9
    assert stats["adjacent_distinguishable_share"] == 1.0
    assert stats["indistinguishable_from_leader_count"] == 0
    assert stats["g_top_ten_meets_bar"] is True
    assert stats["phi_top_ten_meets_bar"] is True
    assert stats["full_field_masks_top_ten"] is False
    assert stats["g_drop_full_to_top_ten"] == \
        pytest.approx(0.01)


def test_leader_indistinguishable_block():
    receipt = _receipt("leader_indistinguishable_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "leader_claim_indistinguishable_from_runner_up"]
    assert _names(receipt.reviews) == [
        "adjacent_indistinguishable_pairs",
        "models_indistinguishable_from_leader"]
    stats = receipt.stats
    # Runner-up 0.949: margin 0.001, inside the
    # roughly 0.0028 separation required.
    assert stats["leader_margin"] == pytest.approx(0.001)
    assert stats["leader_distinguishable_from_runner_up"] \
        is False
    assert stats["adjacent_indistinguishable_count"] == 1
    assert stats["indistinguishable_adjacent_pairs"] == [
        ["m01", "m02"]]
    assert stats["adjacent_distinguishable_share"] == \
        pytest.approx(8.0 / 9.0)
    assert stats["models_indistinguishable_from_leader"] == [
        "m02"]


def test_g_below_bar_leader_block():
    receipt = _receipt("g_below_bar_leader_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "leader_claim_g_top_ten_below_bar"]
    # Full-field 0.96 clears the bar while the
    # top-ten 0.80 does not, so masking reviews.
    assert _names(receipt.reviews) == [
        "g_top_ten_below_bar",
        "full_field_masks_top_ten_weakness"]
    assert receipt.stats["g_top_ten_meets_bar"] is False


def test_missing_g_leader_block():
    receipt = _receipt("missing_g_leader_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "leader_claim_g_top_ten_missing"]
    assert _names(receipt.reviews) == ["g_top_ten_missing"]
    stats = receipt.stats
    assert stats["g_top_ten"] is None
    assert stats["g_top_ten_meets_bar"] is None
    # Masking is undefined without both numbers.
    assert stats["full_field_masks_top_ten"] is None
    assert stats["g_drop_full_to_top_ten"] is None


def test_reliable_ranking_indistinguishable_block():
    receipt = _receipt(
        "reliable_ranking_indistinguishable_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "reliable_ranking_claim_adjacent_indistinguishable"]


def test_absolute_claim_phi_block():
    receipt = _receipt("absolute_claim_phi_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "absolute_claim_phi_top_ten_below_bar"]
    assert _names(receipt.reviews) == [
        "phi_top_ten_below_bar"]
    assert receipt.stats["phi_top_ten_meets_bar"] is False


def test_claimed_margin_mismatch_block():
    receipt = _receipt("claimed_margin_mismatch_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "claimed_leader_margin_mismatch"]
    assert receipt.reviews == []


def test_generic_headline_unsupported_leader_block():
    receipt = _receipt(
        "generic_headline_unsupported_leader_block")
    assert receipt.verdict == "BLOCK"
    # The number matches the leader score
    # exactly; the generic label still blocks
    # over an unsupported leader.
    assert _names(receipt.blocks) == [
        "generic_headline_over_unsupported_leader"]


def test_short_field_review():
    receipt = _receipt("short_field_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["short_field"]
    stats = receipt.stats
    assert stats["total_models"] == 6
    assert stats["top_ten_count"] == 6
    assert stats["short_field"] is True
    assert stats["thin_field"] is False
    # Leader 0.95 down to sixth 0.90; no eleventh.
    assert stats["top_ten_spread"] == pytest.approx(0.05)
    assert stats["cutoff_gap"] is None
    assert stats["cutoff_distinguishable"] is None
    assert stats["adjacent_distinguishable_share"] == 1.0


def test_cutoff_shaky_review():
    receipt = _receipt("cutoff_shaky_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "cutoff_gap_indistinguishable"]
    stats = receipt.stats
    # Tenth 0.86, eleventh 0.859.
    assert stats["cutoff_gap"] == pytest.approx(0.001)
    assert stats["cutoff_distinguishable"] is False
    assert stats["adjacent_distinguishable_share"] == 1.0


def test_full_field_masking_review():
    receipt = _receipt("full_field_masking_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert _names(receipt.reviews) == [
        "g_top_ten_below_bar",
        "full_field_masks_top_ten_weakness"]
    stats = receipt.stats
    assert stats["full_field_masks_top_ten"] is True
    assert stats["g_drop_full_to_top_ten"] == \
        pytest.approx(0.15)


def test_empty_case_review_undefined_none():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "no_models_supplied", "g_top_ten_missing",
        "phi_top_ten_missing"]
    stats = receipt.stats
    assert stats["total_models"] == 0
    assert stats["leader_id"] is None
    assert stats["leader_score"] is None
    assert stats["leader_margin"] is None
    assert stats["top_ten_spread"] is None
    assert stats["cutoff_gap"] is None
    assert stats["adjacent_distinguishable_share"] is None
    assert stats["full_field_masks_top_ten"] is None


def test_beats_claim_ready():
    receipt = _receipt("beats_claim_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []


def test_beats_claim_reversed_block():
    receipt = _receipt("beats_claim_reversed_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "beats_claim_not_ahead"]
    assert receipt.reviews == []


def test_se_unmeasured_leader_block():
    receipt = _receipt("se_unmeasured_leader_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "leader_claim_distinguishability_unmeasured"]
    assert _names(receipt.reviews) == [
        "pairwise_distinguishability_unmeasured"]
    stats = receipt.stats
    assert stats["leader_distinguishable_from_runner_up"] \
        is None
    assert stats["adjacent_unmeasured_count"] == 9
    # The share is undefined, never a partial one.
    assert stats["adjacent_distinguishable_share"] is None
    assert stats["indistinguishable_from_leader_count"] == 0


def test_thin_field_review():
    receipt = audit_top_ten_reliability(
        _custom(_field(count=12)))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["thin_field"]
    assert receipt.stats["thin_field"] is True
    assert receipt.stats["short_field"] is False


def test_leader_claim_not_ranked_first_block():
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(claims_leader="m02")))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "leader_claim_not_ranked_first"]


def test_unknown_model_claims_block_by_name():
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(claims_leader="ghost")))
    assert _names(receipt.blocks) == [
        "leader_claim_unknown_model"]
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claims_beats=[["m01", "ghost"]])))
    assert _names(receipt.blocks) == [
        "beats_claim_unknown_model"]
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claims_absolute_score=[["ghost", 0.5]])))
    assert _names(receipt.blocks) == [
        "absolute_claim_unknown_model"]


def test_beats_indistinguishable_and_unmeasured_block():
    photo = _field()
    photo[1] = ModelRow(model_id="m02", score=0.949,
                        standard_error=0.001)
    receipt = audit_top_ten_reliability(_custom(
        photo, claims=SummaryRow(
            claims_beats=[["m01", "m02"]])))
    assert _names(receipt.blocks) == [
        "beats_claim_indistinguishable"]
    receipt = audit_top_ten_reliability(_custom(
        _field(standard_error=None),
        claims=SummaryRow(claims_beats=[["m01", "m02"]])))
    assert _names(receipt.blocks) == [
        "beats_claim_distinguishability_unmeasured"]


def test_beats_claim_without_g_block():
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claims_beats=[["m01", "m02"]]),
        g_top_ten=None))
    assert _names(receipt.blocks) == [
        "beats_claim_g_top_ten_missing"]
    assert _names(receipt.reviews) == ["g_top_ten_missing"]


def test_reliable_ranking_too_few_and_unmeasured_block():
    receipt = audit_top_ten_reliability(_custom(
        _field(count=1),
        claims=SummaryRow(claims_reliable_ranking=True)))
    assert _names(receipt.blocks) == [
        "reliable_ranking_claim_too_few_models"]
    assert _names(receipt.reviews) == ["short_field"]
    assert receipt.stats["leader_margin"] is None
    receipt = audit_top_ten_reliability(_custom(
        _field(standard_error=None),
        claims=SummaryRow(claims_reliable_ranking=True)))
    assert _names(receipt.blocks) == [
        "reliable_ranking_claim_adjacent_unmeasured"]


def test_absolute_claim_mismatch_and_missing_phi_block():
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claims_absolute_score=[["m01", 0.90]])))
    assert _names(receipt.blocks) == [
        "absolute_claim_score_mismatch"]
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claims_absolute_score=[["m01", 0.95]]),
        phi_top_ten=None))
    assert _names(receipt.blocks) == [
        "absolute_claim_phi_top_ten_missing"]
    assert _names(receipt.reviews) == ["phi_top_ten_missing"]


def test_absolute_claim_within_tolerance_ready():
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claims_absolute_score=[["m01", 0.954]])))
    assert receipt.verdict == "READY"


def test_claimed_margin_without_measurement_block():
    receipt = audit_top_ten_reliability(_custom(
        _field(count=1),
        claims=SummaryRow(claimed_leader_margin=0.01)))
    assert _names(receipt.blocks) == [
        "claimed_margin_without_measurement"]


def test_claimed_label_quantities():
    for label, rate in (("leader_margin", 0.01),
                        ("g_top_ten", 0.95),
                        ("phi", 0.94),
                        ("cutoff_gap", 0.01),
                        ("top_ten_spread", 0.09),
                        ("adjacent_distinguishable_share", 1.0)):
        receipt = audit_top_ten_reliability(_custom(
            _field(), claims=SummaryRow(
                claimed_rate=rate, claimed_label=label)))
        assert receipt.blocks == [], label


def test_unrecognised_claim_label_blocks():
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claimed_rate=0.95, claimed_label="vibes")))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "unrecognised_claim_label"]


def test_headline_without_measurement_block():
    receipt = audit_top_ten_reliability(_custom(
        _field(count=6), claims=SummaryRow(
            claimed_rate=0.01, claimed_label="cutoff_gap")))
    assert _names(receipt.blocks) == [
        "headline_without_measurement"]


def test_generic_headline_supported_ready_and_mismatch():
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claimed_rate=0.95, claimed_label="overall")))
    assert receipt.verdict == "READY"
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(
            claimed_rate=0.90, claimed_label="overall")))
    assert _names(receipt.blocks) == ["claimed_rate_mismatch"]


def test_claimed_rate_without_label_promises_leader_score():
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(claimed_rate=0.90)))
    assert _names(receipt.blocks) == ["claimed_rate_mismatch"]
    receipt = audit_top_ten_reliability(_custom(
        _field(), claims=SummaryRow(claimed_rate=0.95)))
    assert receipt.verdict == "READY"


def test_dict_input_with_aliases_and_flat_summary():
    receipt = audit_top_ten_reliability({
        "name": "dict_case",
        "benchmark_id": "bench",
        "models": [
            {"id": "a", "score": 0.9, "se": 0.001},
            {"id": "b", "score": 0.8, "stderr": 0.001}],
        "g": 0.95,
        "phi": 0.94,
        "leader": "a",
        "synthetic": True})
    assert receipt.blocks == []
    assert _names(receipt.reviews) == ["short_field"]
    assert receipt.stats["leader_id"] == "a"
    assert receipt.stats["leader_margin"] == \
        pytest.approx(0.1)
    assert receipt.stats["benchmark"] == "bench"


def test_bare_list_input_reviews():
    receipt = audit_run([ModelRow(model_id="a", score=0.9)])
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "short_field", "g_top_ten_missing",
        "phi_top_ten_missing", "no_headline_presented"]


def test_claim_dict_forms_normalise():
    claims = SummaryRow(
        claims_beats={"winner": "m01", "loser": "m02"},
        claims_absolute_score={"id": "m01", "score": 0.95})
    assert claims.claims_beats == [["m01", "m02"]]
    assert claims.claims_absolute_score == [["m01", 0.95]]
    claims = SummaryRow(claims_beats=["m01", "m02"],
                        claims_absolute_score=["m01", 0.95])
    assert claims.claims_beats == [["m01", "m02"]]
    assert claims.claims_absolute_score == [["m01", 0.95]]


def test_alias_and_canonical_together_rejected():
    with pytest.raises(ValueError):
        audit_top_ten_reliability({"models": [
            {"id": "a", "model_id": "a", "score": 0.9}]})
    with pytest.raises(ValueError):
        audit_top_ten_reliability({
            "models": [], "g": 0.95, "g_top_ten": 0.95})


def test_flat_and_nested_summary_together_rejected():
    with pytest.raises(ValueError):
        audit_top_ten_reliability({
            "models": _field(),
            "summary": SummaryRow(),
            "claims_leader": "m01"})


def test_duplicate_model_id_rejected():
    with pytest.raises(ValueError):
        TopTenReliabilityRun(models=[
            ModelRow(model_id="a", score=0.9),
            ModelRow(model_id="a", score=0.8)])


def test_score_out_of_range_and_bool_rejected():
    with pytest.raises(ValueError):
        ModelRow(model_id="a", score=1.5)
    with pytest.raises(ValueError):
        ModelRow(model_id="a", score=-0.1)
    with pytest.raises(ValueError):
        ModelRow(model_id="a", score=True)


def test_negative_standard_error_rejected():
    with pytest.raises(ValueError):
        ModelRow(model_id="a", score=0.9,
                 standard_error=-0.001)


def test_coefficient_out_of_range_rejected():
    with pytest.raises(ValueError):
        _custom(_field(), g_top_ten=1.2)
    with pytest.raises(ValueError):
        _custom(_field(), phi_top_ten=-0.1)
    with pytest.raises(ValueError):
        _custom(_field(), g_full_field=2.0)


def test_non_bool_ranking_claim_rejected():
    with pytest.raises(ValueError):
        SummaryRow(claims_reliable_ranking="yes")


def test_claimed_values_out_of_range_rejected():
    with pytest.raises(ValueError):
        SummaryRow(claimed_leader_margin=1.5)
    with pytest.raises(ValueError):
        SummaryRow(claimed_rate=-0.1)
    with pytest.raises(ValueError):
        SummaryRow(claims_absolute_score=[["m01", 1.5]])


def test_self_beats_and_malformed_claims_rejected():
    with pytest.raises(ValueError):
        SummaryRow(claims_beats=[["m01", "m01"]])
    with pytest.raises(ValueError):
        SummaryRow(claims_beats=[["m01"]])
    with pytest.raises(ValueError):
        SummaryRow(claims_absolute_score=[["m01"]])


def test_models_must_be_supplied():
    with pytest.raises(ValueError):
        TopTenReliabilityRun()
    with pytest.raises(ValueError):
        audit_top_ten_reliability({"name": "no_models"})


def test_tie_breaks_by_id_and_is_not_a_lead():
    models = [
        ModelRow(model_id="b", score=0.9,
                 standard_error=0.001),
        ModelRow(model_id="a", score=0.9,
                 standard_error=0.001),
        ModelRow(model_id="c", score=0.8,
                 standard_error=0.001)]
    receipt = audit_top_ten_reliability(_custom(models))
    stats = receipt.stats
    assert stats["ranked_model_ids"] == ["a", "b", "c"]
    assert stats["leader_margin"] == 0.0
    assert stats["leader_distinguishable_from_runner_up"] \
        is False
    assert stats["models_indistinguishable_from_leader"] == [
        "b"]


def test_zero_standard_errors_separate_real_gap():
    models = [
        ModelRow(model_id="a", score=0.9, standard_error=0),
        ModelRow(model_id="b", score=0.8, standard_error=0)]
    receipt = audit_top_ten_reliability(_custom(models))
    assert receipt.stats[
        "leader_distinguishable_from_runner_up"] is True


def test_distinguishability_threshold_is_strict():
    # Difference exactly at 1.96 combined standard
    # errors does not strictly exceed it.
    gap = 1.96 * math.sqrt(0.01 ** 2 + 0.01 ** 2)
    models = [
        ModelRow(model_id="a", score=0.9,
                 standard_error=0.01),
        ModelRow(model_id="b", score=0.9 - gap,
                 standard_error=0.01)]
    receipt = audit_top_ten_reliability(_custom(models))
    assert receipt.stats[
        "leader_distinguishable_from_runner_up"] is False


def test_breakdown_keys():
    breakdown = top_ten_breakdown(
        _run("leader_indistinguishable_block"))
    assert breakdown["leader_id"] == "m01"
    assert breakdown["leader_margin"] == pytest.approx(0.001)
    assert breakdown["adjacent_indistinguishable_count"] == 1
    assert breakdown["indistinguishable_from_leader_count"] \
        == 1
    assert breakdown["g_top_ten"] == pytest.approx(0.95)


def test_summary_line_and_to_dict():
    receipt = _receipt("leader_indistinguishable_block")
    text = summary(receipt)
    assert "leader_indistinguishable_block: BLOCK" in text
    assert "indistinguishable-from-leader 1" in text
    payload = receipt.to_dict()
    assert payload["verdict"] == "BLOCK"
    assert payload["stats"]["quantity_bases"][
        "adjacent_distinguishable_share"]
    assert payload["prior_art"][0]["name"] == "Hardy et al."
    assert receipt["name"] == "leader_indistinguishable_block"


def test_name_override():
    receipt = audit_top_ten_reliability(
        _run("clean_top_ten_ready"), name="renamed")
    assert receipt.name == "renamed"
    assert receipt.verdict == "READY"


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios())
    by_name = dict((row["scenario"], row) for row in rows)
    assert by_name["clean_top_ten_ready"]["verdict"] == "READY"
    assert by_name["leader_indistinguishable_block"][
        "indistinguishable_from_leader_count"] == 1
    assert by_name["empty_case_review"]["leader_margin"] \
        is None
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] ==
               "top_ten_reliability_receipt" for row in rows)


def test_every_scenario_verdict_pinned():
    expected = {
        "clean_top_ten_ready": "READY",
        "leader_indistinguishable_block": "BLOCK",
        "g_below_bar_leader_block": "BLOCK",
        "missing_g_leader_block": "BLOCK",
        "reliable_ranking_indistinguishable_block": "BLOCK",
        "absolute_claim_phi_block": "BLOCK",
        "claimed_margin_mismatch_block": "BLOCK",
        "generic_headline_unsupported_leader_block": "BLOCK",
        "short_field_review": "REVIEW",
        "cutoff_shaky_review": "REVIEW",
        "full_field_masking_review": "REVIEW",
        "empty_case_review": "REVIEW",
        "beats_claim_ready": "READY",
        "beats_claim_reversed_block": "BLOCK",
        "se_unmeasured_leader_block": "BLOCK",
    }
    actual = dict(
        (run.name, audit_top_ten_reliability(run).verdict)
        for run in reference_scenarios())
    assert actual == expected
