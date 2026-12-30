"""Tests for the seed spread receipt.

Reference arms are synthetic with round
counts; expected values below are computed
by hand from those counts.
"""

import math

import pytest

from trustrun.seed_spread_receipt import (
    BuyerBar,
    SeedRow,
    SeedSpreadRun,
    arm_breakdown,
    audit_run,
    audit_seed_spread,
    labeled_rows,
    rank_arms,
    reference_arms,
    seeds_needed_for_se,
    summary,
)


def _run(name):
    for run in reference_arms():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_seed_spread(_run(name))


def _arm_rows(arm, memory, feedback, successes,
              attempted=100, **kwargs):
    return [
        SeedRow(arm=arm, memory_mode=memory,
                feedback_detail=feedback,
                seed_id="s%d" % (index + 1),
                tasks_attempted=attempted,
                tasks_succeeded=count, **kwargs)
        for index, count in enumerate(successes)]


def _names(findings):
    return [finding.split(":")[0]
            for finding in findings]


def test_reference_scenarios_and_verdicts():
    expected = {
        "clean_memory_beats_control": "READY",
        "path_dependent_memory": "BLOCK",
        "best_seed_headline": "BLOCK",
        "single_seed_arm": "BLOCK",
        "no_control_memory_claim": "BLOCK",
        "feedback_pricing_pair": "READY",
        "ranking_inversion_pair": "REVIEW",
        "honest_wide_spread_above_floor": "READY",
        "selected_seed_headline": "BLOCK",
        "label_conflation_median": "BLOCK",
    }
    runs = reference_arms()
    assert [run.name for run in runs] == \
        list(expected)
    for run in runs:
        assert run.synthetic is True
        receipt = audit_seed_spread(run)
        assert receipt.verdict == expected[run.name]
        assert receipt.synthetic is True


def test_clean_arm_rates_recomputed():
    receipt = _receipt("clean_memory_beats_control")
    memory = receipt.stats["arms"]["memory_external"]
    assert memory["per_seed_rates"] == {
        "s1": 0.82, "s2": 0.84, "s3": 0.80}
    assert memory["mean_rate"] == pytest.approx(0.82)
    assert memory["median_rate"] == pytest.approx(0.82)
    assert memory["seed_sd"] == pytest.approx(0.02)
    assert memory["rate_range"] == pytest.approx(0.04)
    assert memory["worst_seed"] == {
        "seed_id": "s3", "rate": 0.80}
    assert memory["best_seed"] == {
        "seed_id": "s2", "rate": 0.84}
    assert memory["pooled_rate"] == \
        pytest.approx(246 / 300.0)
    assert receipt.arm_verdicts == {
        "control": "READY",
        "memory_external": "READY"}


def test_control_comparison_deltas():
    receipt = _receipt("clean_memory_beats_control")
    (entry,) = receipt.stats["control_comparisons"]
    assert entry["arm"] == "memory_external"
    assert entry["control_arm"] == "control"
    assert entry["matched_feedback_detail"] is True
    assert entry["mean_delta"] == pytest.approx(0.12)
    assert entry["worst_seed_delta"] == \
        pytest.approx(0.12)
    assert entry["seed_sd_ratio"] == pytest.approx(1.0)
    assert entry["exploration_steps_delta_per_seed"] \
        == pytest.approx(-150.0)
    assert entry["cost_delta_per_seed"] == \
        pytest.approx(20.0)
    assert entry["tokens_delta_per_seed"] == \
        pytest.approx(-1000.0)


def test_path_dependent_blocks_mean_masks_floor():
    receipt = _receipt("path_dependent_memory")
    memory = receipt.stats["arms"][
        "memory_file_store"]
    assert memory["mean_rate"] == \
        pytest.approx(230 / 300.0)
    assert memory["worst_seed_rate"] == \
        pytest.approx(0.40)
    assert memory["seed_sd"] == pytest.approx(
        math.sqrt(0.1008333333), abs=1e-6)
    names = _names(receipt.blocks)
    assert "mean_masks_floor" in names
    assert "below_buyer_worst_seed_bar" in names
    assert "above_buyer_sd_bar" in names
    assert receipt.arm_verdicts["control"] == "READY"


def test_best_seed_headline_blocks_by_name():
    receipt = _receipt("best_seed_headline")
    assert _names(receipt.blocks) == [
        "best_seed_headline"]
    memory = receipt.stats["arms"]["memory_external"]
    assert memory["mean_rate"] == \
        pytest.approx(224 / 300.0)
    assert memory["best_seed_rate"] == \
        pytest.approx(0.88)


def test_single_seed_sd_undefined_and_blocks():
    receipt = _receipt("single_seed_arm")
    solo = receipt.stats["arms"]["solo"]
    assert solo["seed_sd"] is None
    assert solo["se_of_mean"] is None
    assert solo["seeds_needed_total"] is None
    assert solo["extra_seeds_needed"] is None
    names = _names(receipt.blocks)
    assert "single_seed_go_decision" in names
    assert "single_seed_headline" in names
    assert receipt.stats["ranking"][
        "unrankable_arms"][0]["arm"] == "solo"


def test_no_control_memory_claim_blocks():
    receipt = _receipt("no_control_memory_claim")
    assert _names(receipt.blocks) == ["no_control"]
    (entry,) = receipt.stats["control_comparisons"]
    assert entry["control_arm"] is None
    assert entry["mean_delta"] is None
    assert entry["seed_sd_ratio"] is None


def test_no_control_without_claim_reviews():
    rows = _arm_rows("mem", "external", "binary",
                     [82, 84, 80])
    receipt = audit_seed_spread(rows)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_control"]


def test_feedback_pricing_pair():
    receipt = _receipt("feedback_pricing_pair")
    (entry,) = receipt.stats["feedback_pricing"]
    assert entry["from_arm"] == "feedback_binary"
    assert entry["to_arm"] == "feedback_detailed"
    assert entry["mean_gain"] == pytest.approx(0.08)
    assert entry["worst_seed_gain"] == \
        pytest.approx(0.08)
    assert entry["extra_cost_per_seed"] == \
        pytest.approx(60.0)
    assert entry["extra_tokens_per_seed"] == \
        pytest.approx(6000.0)
    assert entry["gain_per_extra_cost_unit"] == \
        pytest.approx(0.08 / 60.0)
    assert entry["gain_per_1k_extra_tokens"] == \
        pytest.approx(0.08 / 6.0)
    assert entry["cost_per_success_from"] == \
        pytest.approx(300 / 210.0)
    assert entry["cost_per_success_to"] == \
        pytest.approx(480 / 234.0)


def test_cheapest_arm_meeting_bar():
    receipt = _receipt("feedback_pricing_pair")
    cheapest = receipt.stats["cheapest"][
        "cheapest_arm_meeting_bar"]
    assert cheapest["arm"] == "feedback_binary"
    assert cheapest["cost_per_success"] == \
        pytest.approx(300 / 210.0)


def test_cheapest_unpriced_arm_named_not_zero():
    rows = _arm_rows("plain", "none", "binary",
                     [82, 84, 80])
    receipt = audit_seed_spread(rows)
    cheapest = receipt.stats["cheapest"]
    assert cheapest["cheapest_arm_meeting_bar"] is None
    assert cheapest["unpriced_arms_meeting_bar"] == [
        "plain"]


def test_ranking_inversion_pair():
    receipt = _receipt("ranking_inversion_pair")
    ranking = receipt.stats["ranking"]
    assert ranking["best_by_mean"] == "spiky"
    assert ranking["best_by_worst_seed"] == "steady"
    assert ranking["inversion_count"] == 1
    assert ranking["kendall_tau"] == pytest.approx(-1.0)
    (inversion,) = ranking["inversions"]
    assert inversion["mean_winner"] == "spiky"
    assert inversion["worst_seed_winner"] == "steady"
    assert receipt.arm_verdicts == {
        "spiky": "READY", "steady": "READY"}
    assert _names(receipt.reviews) == [
        "ranking_inversion"]


def test_honest_wide_spread_ready_when_bar_allows():
    receipt = _receipt(
        "honest_wide_spread_above_floor")
    wide = receipt.stats["arms"]["wide"]
    assert wide["mean_rate"] == \
        pytest.approx(250 / 300.0)
    assert wide["worst_seed_rate"] == \
        pytest.approx(0.65)
    assert wide["seed_sd"] == pytest.approx(
        0.175594, abs=1e-6)
    assert receipt.verdict == "READY"
    # The same rows under the default SD bar block.
    strict = audit_seed_spread(
        _run("honest_wide_spread_above_floor"),
        buyer_bar=BuyerBar())
    assert strict.verdict == "BLOCK"
    assert "above_buyer_sd_bar" in _names(
        strict.blocks)


def test_selected_seed_headline_blocks():
    receipt = _receipt("selected_seed_headline")
    assert _names(receipt.blocks) == [
        "selected_seed_provenance"]


def test_label_conflation_median_blocks():
    receipt = _receipt("label_conflation_median")
    assert _names(receipt.blocks) == [
        "label_conflation"]
    assert "median_rate" in receipt.blocks[0]


def test_label_conflation_worst_seed():
    rows = _arm_rows(
        "plain", "none", "binary", [90, 80, 64],
        claimed_rate=0.64, claimed_label="mean")
    receipt = audit_seed_spread(rows)
    assert "label_conflation" in _names(receipt.blocks)
    assert "worst_seed_rate" in receipt.blocks[0]


def test_honest_best_seed_label_does_not_block():
    rows = _arm_rows(
        "plain", "none", "binary", [88, 72, 64],
        claimed_rate=0.88, claimed_label="best_seed")
    receipt = audit_seed_spread(rows)
    assert receipt.verdict == "READY"


def test_single_seed_subset_headline_blocks():
    rows = _arm_rows(
        "plain", "none", "binary", [82, 84, 80],
        claimed_rate=0.84, claimed_label="mean",
        headline_seed_ids=("s2",))
    receipt = audit_seed_spread(rows)
    names = _names(receipt.blocks)
    assert "single_seed_headline" in names
    assert "selected_seed_provenance" in names


def test_unknown_headline_seed_blocks():
    rows = _arm_rows(
        "plain", "none", "binary", [82, 84, 80],
        claimed_rate=0.82, claimed_label="mean",
        headline_seed_ids=("s1", "s2", "s9"))
    receipt = audit_seed_spread(rows)
    assert "selected_seed_provenance" in _names(
        receipt.blocks)


def test_claimed_rate_mismatch_blocks():
    rows = _arm_rows(
        "plain", "none", "binary", [82, 84, 80],
        claimed_rate=0.75, claimed_label="mean")
    receipt = audit_seed_spread(rows)
    assert _names(receipt.blocks) == [
        "claimed_rate_mismatch"]


def test_unknown_claimed_label_blocks():
    rows = _arm_rows(
        "plain", "none", "binary", [82, 84, 80],
        claimed_rate=0.82, claimed_label="vibes")
    receipt = audit_seed_spread(rows)
    assert "unknown_claimed_label" in _names(
        receipt.blocks)


def test_buyer_bar_failures_named_per_quantity():
    rows = _arm_rows("plain", "none", "binary",
                     [60, 62, 58], cost=100.0)
    receipt = audit_seed_spread(
        rows, buyer_bar=BuyerBar(
            max_cost_per_success=1.0))
    names = _names(receipt.blocks)
    assert "below_buyer_mean_bar" in names
    assert "below_buyer_worst_seed_bar" in names
    assert "above_buyer_cost_bar" in names
    plain = receipt.stats["arms"]["plain"]
    assert plain["buyer_bar"]["meets"] is False
    assert plain["cost_per_success"] == \
        pytest.approx(300 / 180.0)


def test_cost_bar_unverifiable_reviews():
    rows = _arm_rows("plain", "none", "binary",
                     [82, 84, 80])
    receipt = audit_seed_spread(
        rows, buyer_bar=BuyerBar(
            max_cost_per_success=5.0))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "cost_bar_unverifiable"]
    plain = receipt.stats["arms"]["plain"]
    assert plain["buyer_bar"]["meets"] is None
    assert plain["cost_per_success"] is None


def test_two_seeds_cannot_ready():
    rows = _arm_rows("plain", "none", "binary",
                     [82, 84])
    receipt = audit_seed_spread(rows)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["few_seeds"]
    assert receipt.stats["arms"]["plain"][
        "seed_sd"] == pytest.approx(
            math.sqrt(0.0002))


def test_even_seed_median_and_sd():
    rows = _arm_rows("plain", "none", "binary",
                     [60, 70, 80, 90])
    receipt = audit_seed_spread(rows)
    plain = receipt.stats["arms"]["plain"]
    assert plain["median_rate"] == pytest.approx(0.75)
    assert plain["mean_rate"] == pytest.approx(0.75)
    assert plain["seed_sd"] == pytest.approx(
        math.sqrt(0.05 / 3.0))
    assert receipt.verdict == "READY"


def test_kendall_tau_b_with_ties():
    rows = (
        _arm_rows("a", "none", "binary", [90, 80, 70])
        + _arm_rows("b", "none", "binary",
                    [80, 80, 80])
        + _arm_rows("c", "none", "binary",
                    [70, 70, 70]))
    ranking = rank_arms(rows)
    assert ranking["tied_mean_only_pairs"] == 1
    assert ranking["tied_worst_only_pairs"] == 1
    assert ranking["concordant_pairs"] == 1
    assert ranking["discordant_pairs"] == 0
    assert ranking["kendall_tau"] == pytest.approx(0.5)
    by_mean = {entry["arm"]: entry["rank"]
               for entry in ranking["by_mean"]}
    assert by_mean == {"a": 1, "b": 1, "c": 3}


def test_kendall_tau_undefined_when_all_tied():
    rows = (
        _arm_rows("a", "none", "binary", [80, 80, 80])
        + _arm_rows("b", "none", "binary",
                    [80, 80, 80]))
    ranking = rank_arms(rows)
    assert ranking["tied_both_pairs"] == 1
    assert ranking["kendall_tau"] is None


def test_sd_ratio_none_when_control_sd_zero():
    rows = (
        _arm_rows("control", "none", "binary",
                  [70, 70, 70])
        + _arm_rows("mem", "external", "binary",
                    [82, 84, 80]))
    receipt = audit_seed_spread(rows)
    (entry,) = receipt.stats["control_comparisons"]
    assert entry["seed_sd_ratio"] is None
    assert entry["mean_delta"] == pytest.approx(0.12)


def test_unmatched_control_reviews():
    rows = (
        _arm_rows("control", "none", "detailed",
                  [70, 72, 68])
        + _arm_rows("mem", "external", "binary",
                    [82, 84, 80],
                    claimed_rate=0.82,
                    claimed_label="mean"))
    receipt = audit_seed_spread(rows)
    (entry,) = receipt.stats["control_comparisons"]
    assert entry["matched_feedback_detail"] is False
    assert "unmatched_control" in _names(
        receipt.reviews)


def test_memory_no_mean_gain_reviews():
    rows = (
        _arm_rows("control", "none", "binary",
                  [82, 84, 80])
        + _arm_rows("mem", "external", "binary",
                    [82, 84, 80],
                    claimed_rate=0.82,
                    claimed_label="mean"))
    receipt = audit_seed_spread(rows)
    assert receipt.arm_verdicts["mem"] == "REVIEW"
    assert "memory_no_mean_gain" in _names(
        receipt.reviews)


def test_feedback_gain_undefined_without_cost():
    rows = (
        _arm_rows("bin", "none", "binary",
                  [70, 72, 68])
        + _arm_rows("det", "none", "detailed",
                    [78, 80, 76]))
    receipt = audit_seed_spread(rows)
    (entry,) = receipt.stats["feedback_pricing"]
    assert entry["extra_cost_per_seed"] is None
    assert entry["gain_per_extra_cost_unit"] is None
    assert entry["gain_per_1k_extra_tokens"] is None
    assert entry["mean_gain"] == pytest.approx(0.08)


def test_feedback_gain_undefined_when_cheaper():
    rows = (
        _arm_rows("bin", "none", "binary",
                  [70, 72, 68], cost=160.0,
                  tokens=16000.0)
        + _arm_rows("det", "none", "detailed",
                    [78, 80, 76], cost=100.0,
                    tokens=10000.0))
    receipt = audit_seed_spread(rows)
    (entry,) = receipt.stats["feedback_pricing"]
    assert entry["extra_cost_per_seed"] == \
        pytest.approx(-60.0)
    assert entry["gain_per_extra_cost_unit"] is None
    assert entry["gain_per_1k_extra_tokens"] is None


def test_feedback_detail_no_gain_reviews():
    rows = (
        _arm_rows("bin", "none", "binary",
                  [78, 80, 76], cost=100.0)
        + _arm_rows("det", "none", "detailed",
                    [70, 72, 68], cost=160.0))
    receipt = audit_seed_spread(rows)
    assert receipt.verdict == "REVIEW"
    assert "feedback_detail_no_gain" in _names(
        receipt.reviews)
    (entry,) = receipt.stats["feedback_pricing"]
    assert entry["mean_gain"] == pytest.approx(-0.08)
    assert entry["gain_per_extra_cost_unit"] == \
        pytest.approx(-0.08 / 60.0)


def test_partial_cost_is_none_not_partial_total():
    rows = _arm_rows("plain", "none", "binary",
                     [82, 84, 80], cost=100.0)
    rows[1].cost = None
    receipt = audit_seed_spread(rows)
    plain = receipt.stats["arms"]["plain"]
    assert plain["total_cost"] is None
    assert plain["cost_per_success"] is None


def test_extra_seeds_estimate_arithmetic():
    assert seeds_needed_for_se(0.02, 3, 0.02)[
        "seeds_needed_total"] == 1
    wide = seeds_needed_for_se(0.175594, 3, 0.02)
    assert wide["seeds_needed_total"] == 78
    assert wide["extra_seeds_needed"] == 75
    assert seeds_needed_for_se(None, 1)[
        "extra_seeds_needed"] is None
    zero = seeds_needed_for_se(0.0, 3)
    assert zero["seeds_needed_total"] == 1
    assert zero["extra_seeds_needed"] == 0
    with pytest.raises(ValueError):
        seeds_needed_for_se(0.1, 3, 0.0)


def test_arm_extra_seeds_from_observed_sd():
    receipt = _receipt(
        "honest_wide_spread_above_floor")
    wide = receipt.stats["arms"]["wide"]
    assert wide["se_of_mean"] == pytest.approx(
        wide["seed_sd"] / math.sqrt(3))
    assert wide["seeds_needed_total"] == 78
    assert wide["extra_seeds_needed"] == 75


def test_unequal_seed_denominators_named():
    rows = [
        SeedRow(arm="plain", memory_mode="none",
                feedback_detail="binary",
                seed_id="s1", tasks_attempted=10,
                tasks_succeeded=9),
        SeedRow(arm="plain", memory_mode="none",
                feedback_detail="binary",
                seed_id="s2", tasks_attempted=100,
                tasks_succeeded=50),
        SeedRow(arm="plain", memory_mode="none",
                feedback_detail="binary",
                seed_id="s3", tasks_attempted=100,
                tasks_succeeded=80),
    ]
    receipt = audit_seed_spread(rows)
    plain = receipt.stats["arms"]["plain"]
    assert plain["mean_rate"] == pytest.approx(
        (0.9 + 0.5 + 0.8) / 3.0)
    assert plain["pooled_rate"] == pytest.approx(
        139 / 210.0)
    assert "unequal_seed_denominators" in _names(
        receipt.reviews)


def test_small_seed_denominator_reviews():
    rows = _arm_rows("plain", "none", "binary",
                     [8, 8, 8], attempted=10)
    rows[0] = SeedRow(
        arm="plain", memory_mode="none",
        feedback_detail="binary", seed_id="s1",
        tasks_attempted=5, tasks_succeeded=4)
    receipt = audit_seed_spread(rows)
    assert "small_seed_denominator" in _names(
        receipt.reviews)


def test_empty_comparison_blocks():
    receipt = audit_seed_spread([])
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "empty_comparison"]


def test_dict_rows_and_dict_buyer_bar():
    rows = [
        {"arm": "plain", "memory_mode": "none",
         "feedback_detail": "binary",
         "seed_id": "s%d" % index,
         "tasks_attempted": 100,
         "tasks_succeeded": count}
        for index, count in enumerate(
            [82, 84, 80], start=1)]
    receipt = audit_run(
        rows, buyer_bar={"min_mean_success": 0.90})
    assert receipt.verdict == "BLOCK"
    assert "below_buyer_mean_bar" in _names(
        receipt.blocks)


def test_validation_errors():
    with pytest.raises(ValueError):
        SeedRow(arm="a", memory_mode="none",
                feedback_detail="binary",
                seed_id="s1", tasks_attempted=10,
                tasks_succeeded=11)
    with pytest.raises(ValueError):
        SeedRow(arm="a", memory_mode="none",
                feedback_detail="binary",
                seed_id="s1", tasks_attempted=0,
                tasks_succeeded=0)
    with pytest.raises(ValueError):
        SeedRow(arm="a", memory_mode="none",
                feedback_detail="binary",
                seed_id="s1", tasks_attempted=10,
                tasks_succeeded=5, cost=-1.0)
    with pytest.raises(ValueError):
        BuyerBar(min_mean_success=1.5)
    with pytest.raises(ValueError):
        SeedSpreadRun(name="x", rows=[],
                      se_target=0.0)


def test_duplicate_seed_and_mixed_config_raise():
    rows = _arm_rows("plain", "none", "binary",
                     [82, 84])
    rows[1].seed_id = "s1"
    with pytest.raises(ValueError):
        audit_seed_spread(rows)
    mixed = _arm_rows("plain", "none", "binary",
                      [82, 84, 80])
    mixed[1].memory_mode = "external"
    with pytest.raises(ValueError):
        audit_seed_spread(mixed)
    disagree = _arm_rows(
        "plain", "none", "binary", [82, 84, 80],
        claimed_rate=0.82, claimed_label="mean")
    disagree[1].claimed_rate = 0.84
    with pytest.raises(ValueError):
        audit_seed_spread(disagree)


def test_receipt_to_dict_and_prior_art():
    receipt = _receipt("clean_memory_beats_control")
    payload = receipt.to_dict()
    assert payload["verdict"] == "READY"
    names = [entry["name"]
             for entry in payload["prior_art"]]
    assert any("DejaVuBench" in name for name in names)
    assert any("agentaudit" in name for name in names)
    assert any("agentrel" in name for name in names)
    assert any("safety-stats" in name
               for name in names)
    assert any("consistency_seed_report" in name
               for name in names)
    assert receipt["name"] == \
        "clean_memory_beats_control"
    assert "memory_external" in summary(receipt)


def test_arm_breakdown_helper():
    arms = arm_breakdown(
        _run("clean_memory_beats_control"))
    assert set(arms) == {"control", "memory_external"}
    assert arms["control"]["mean_rate"] == \
        pytest.approx(0.70)
    assert arms["control"]["verdict"] == "READY"


def test_labeled_rows_synthetic_and_complete():
    rows = labeled_rows()
    assert len(rows) == len(reference_arms()) == 10
    for row in rows:
        assert row["module"] == "seed_spread_receipt"
        assert row["synthetic"] is True
        assert row["date"] == "2026-12-29"
        assert row["verdict"] in (
            "READY", "REVIEW", "BLOCK")
        assert row["arms"]
    by_name = {row["scenario"]: row for row in rows}
    clean = by_name["clean_memory_beats_control"]
    assert clean["arms"]["memory_external"][
        "mean_rate"] == pytest.approx(0.82)
    assert clean["cheapest_arm_meeting_bar"][
        "arm"] == "control"
    inversion = by_name["ranking_inversion_pair"]
    assert inversion["ranking_inversions"] == 1
    assert inversion["kendall_tau"] == \
        pytest.approx(-1.0)
