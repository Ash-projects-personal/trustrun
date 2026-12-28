"""Tests for the tempo-budget receipt.

Reference arms are deterministic synthetic stub
arms with round counts, so every rate asserted
here can be checked by hand. They are not
measurements of any model.
"""

import pytest

from trustrun.tempo_budget_receipt import (
    FAILURE_MODES,
    POLICIES,
    PRIOR_ART_REGISTRY,
    TEMPOS,
    Decision,
    TempoBudgetRun,
    audit_run,
    compare_runs,
    rank_by_held_out,
    reference_arms,
)


def _arm(name):
    for run in reference_arms():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_run(_arm(name))


def test_reference_arm_verdicts():
    verdicts = dict(
        (r.name, audit_run(r)["verdict"])
        for r in reference_arms())
    assert verdicts == {
        "clean_selector": "READY",
        "always_slow": "BLOCK",
        "always_fast": "BLOCK",
        "overfit_selector": "BLOCK",
        "default_only": "REVIEW",
        "inflated_claim": "BLOCK",
        "small_pool": "REVIEW",
    }


def test_clean_selector_picks_per_family_policy():
    receipt = _receipt("clean_selector")
    assert receipt["selected_policies"] == {
        "family_a": "capped_reasoning",
        "family_b": "fast_react",
    }
    pooled = receipt["pooled_selected_held_out"]
    assert pooled["pass_rate"] == pytest.approx(0.8625)
    assert pooled["late_correct_rate"] == (
        pytest.approx(0.0375))
    assert pooled["missed_window_rate"] == (
        pytest.approx(0.0))
    assert pooled["wrong_fast_rate"] == (
        pytest.approx(0.0875))
    assert pooled["stale_action_rate"] == (
        pytest.approx(0.0125))
    assert receipt["pooled_gain_vs_default"] == (
        pytest.approx(0.20))


def test_clean_selector_tempo_retention():
    receipt = _receipt("clean_selector")
    pooled = receipt["pooled_selected_held_out"]
    assert pooled["by_tempo"]["native"][
        "pass_rate"] == pytest.approx(0.90)
    assert pooled["by_tempo"]["double"][
        "pass_rate"] == pytest.approx(0.75)
    assert pooled["tempo_retention"] == (
        pytest.approx(0.75 / 0.90))
    assert pooled["tempo_drop"] == pytest.approx(0.15)
    entry = receipt["by_family"]["family_a"]
    assert entry["held_out"]["tempo_retention"] == (
        pytest.approx(0.70 / 0.90))


def test_selection_never_sees_held_out():
    # capped_reasoning is perfect on selection and
    # poor held out; the pick follows selection
    # only, and the held-out score exposes it.
    receipt = _receipt("overfit_selector")
    assert receipt["selected_policies"] == {
        "family_a": "capped_reasoning"}
    entry = receipt["by_family"]["family_a"]
    assert entry["selection_pass_rate"] == (
        pytest.approx(1.0))
    assert entry["held_out"]["pass_rate"] == (
        pytest.approx(0.425))


def test_overfit_selector_blocks_on_degradation():
    receipt = _receipt("overfit_selector")
    entry = receipt["by_family"]["family_a"]
    assert entry["degradation"] == pytest.approx(0.575)
    assert entry["gain_vs_default"] == (
        pytest.approx(-0.275))
    assert entry["oracle_policy"] == "full_reasoning"
    assert entry["regret"] == pytest.approx(0.275)
    assert any(
        "picked noise" in b for b in receipt["blocks"])
    assert any(
        "selector is harmful" in b
        for b in receipt["blocks"])


def test_always_slow_late_and_missed_separate():
    receipt = _receipt("always_slow")
    held = receipt["by_family"]["family_a"]["held_out"]
    assert held["late_correct_rate"] == (
        pytest.approx(0.30))
    assert held["missed_window_rate"] == (
        pytest.approx(0.15))
    assert held["wrong_fast_rate"] == pytest.approx(0.0)
    assert held["failure_modes"]["late_correct"] == 12
    assert held["failure_modes"]["missed_window"] == 6
    assert held["tempo_drop"] == pytest.approx(0.30)
    assert any(
        "after the window closed" in b
        for b in receipt["blocks"])


def test_always_fast_wrong_and_stale_separate():
    receipt = _receipt("always_fast")
    held = receipt["by_family"]["family_a"]["held_out"]
    assert held["wrong_fast_rate"] == (
        pytest.approx(0.25))
    assert held["stale_action_rate"] == (
        pytest.approx(0.10))
    assert held["late_correct_rate"] == pytest.approx(0.0)
    assert held["tempo_retention"] == pytest.approx(1.0)
    assert any(
        "buys speed with wrong actions" in b
        for b in receipt["blocks"])


def test_default_only_cannot_sign_selection():
    receipt = _receipt("default_only")
    assert receipt["verdict"] == "REVIEW"
    assert receipt["blocks"] == []
    assert len(receipt["reviews"]) == 2
    assert all(
        "no fork to select from" in r
        for r in receipt["reviews"])


def test_inflated_claim_checked_against_held_out():
    receipt = _receipt("inflated_claim")
    assert receipt["claimed_pass_rate"] == (
        pytest.approx(0.99))
    assert receipt["pass_claim_inflation"] == (
        pytest.approx(0.1275))
    assert receipt["claimed_late_rate"] == (
        pytest.approx(0.0))
    assert receipt["late_claim_gap"] == (
        pytest.approx(0.0375))
    assert any(
        "inflates" in b for b in receipt["blocks"])


def test_understated_late_claim_blocks():
    run = _arm("always_slow")
    claimed = TempoBudgetRun(
        "slow_claimed", run.decisions,
        claimed_late_rate=0.0)
    receipt = audit_run(claimed)
    assert receipt["late_claim_gap"] == (
        pytest.approx(0.30))
    assert any(
        "understates" in b for b in receipt["blocks"])


def test_small_pool_below_minimum_cell():
    receipt = _receipt("small_pool")
    assert receipt["verdict"] == "REVIEW"
    assert receipt["pooled_selected_held_out"][
        "pass_rate"] == pytest.approx(1.0)
    assert any(
        "below 20" in r for r in receipt["reviews"])


def test_no_blended_tempo_score():
    receipt = _receipt("clean_selector")
    assert "tempo_score" not in receipt
    assert "overall_pass_rate" not in receipt
    pooled = receipt["pooled_selected_held_out"]
    for field in ("late_correct_rate",
                  "missed_window_rate",
                  "wrong_fast_rate",
                  "stale_action_rate",
                  "tempo_retention"):
        assert field in pooled


def test_decision_outcomes_and_constants():
    assert TEMPOS == (
        "paused", "half", "native", "double")
    assert FAILURE_MODES == (
        "late_correct", "missed_window",
        "wrong_fast", "stale_action")
    assert len(POLICIES) == 4
    cases = [
        ("pass", True, None),
        ("late_correct", False, "late_correct"),
        ("missed_window", False, "missed_window"),
        ("wrong_fast", False, "wrong_fast"),
        ("stale_action", False, "stale_action"),
    ]
    for index, (outcome, passed, mode) in (
            enumerate(cases)):
        decision = Decision(
            "d%d" % index, "f", "fast_react",
            "selection", "native", outcome=outcome)
        assert decision.passed is passed
        assert decision.failure_mode == mode


def test_unscored_decision_is_counted_not_scored():
    decision = Decision(
        "d1", "f", "fast_react", "held_out", "double")
    assert decision.scored is False
    assert decision.passed is None
    assert decision.failure_mode is None


def test_dict_decisions_accepted():
    run = TempoBudgetRun("dicts", [
        {"decision_id": "a", "family": "f",
         "policy": "fast_react", "split": "selection",
         "tempo": "native", "outcome": "pass",
         "reasoning_tokens": 200},
        {"decision_id": "b", "family": "f",
         "policy": "fast_react", "split": "held_out",
         "tempo": "double", "outcome": "pass",
         "reasoning_tokens": 200},
    ])
    receipt = audit_run(run)
    assert receipt["selected_policies"] == {
        "f": "fast_react"}
    assert receipt["verdict"] == "REVIEW"


def test_no_held_out_blocks():
    decisions = [
        Decision(
            "s%d" % i, "f", policy, "selection",
            "native", outcome="pass")
        for i, policy in enumerate(POLICIES)]
    receipt = audit_run(
        TempoBudgetRun("noheld", decisions))
    assert receipt["verdict"] == "BLOCK"
    assert any(
        "selection is unproven" in b
        for b in receipt["blocks"])


def test_no_selection_blocks():
    decisions = [
        Decision(
            "h%d" % i, "f", "fast_react", "held_out",
            "native", outcome="pass")
        for i in range(3)]
    receipt = audit_run(TempoBudgetRun("nosel", decisions))
    assert receipt["verdict"] == "BLOCK"
    assert receipt["selected_policies"] == {"f": None}


def test_unscored_share_caps_at_review():
    run = _arm("clean_selector")
    decisions = list(run.decisions)
    for i in range(80):
        decisions.append(Decision(
            "unscored-%02d" % i, "family_a",
            "full_reasoning", "held_out", "native"))
    receipt = audit_run(TempoBudgetRun("mixed", decisions))
    assert receipt["unscored_decisions"] == 80
    assert receipt["verdict"] == "REVIEW"


def test_compare_same_pool_valid():
    clean = _arm("clean_selector")
    inflated = _arm("inflated_claim")
    result = compare_runs(
        [clean, inflated], baseline="clean_selector")
    assert result["valid"] is True
    assert result["deltas"][1]["held_out_deltas"][
        "pass_rate"] == pytest.approx(0.0)


def test_compare_different_pools_withholds_deltas():
    result = compare_runs(
        [_arm("clean_selector"), _arm("always_slow")])
    assert result["valid"] is False
    assert result["deltas"] is None
    assert "withheld" in result["invalid_reason"]


def test_compare_unknown_baseline_raises():
    with pytest.raises(ValueError):
        compare_runs(
            [_arm("always_slow")], baseline="missing")


def test_rank_by_held_out_order():
    ranked = rank_by_held_out()
    names = [r["name"] for r in ranked]
    assert names[0] == "small_pool"
    assert names[-1] == "overfit_selector"
    assert names.index("clean_selector") < (
        names.index("always_slow"))


def test_prior_art_registry_credits_measurement():
    arxiv = [e["arxiv"] for e in PRIOR_ART_REGISTRY]
    assert arxiv == [
        "2612.08593", "2608.03034",
        "2611.33513", "2606.26463"]
    assert "22.9%" in PRIOR_ART_REGISTRY[0]["finding"]
    assert "3.7%" in PRIOR_ART_REGISTRY[0]["finding"]


def test_validation():
    with pytest.raises(ValueError):
        Decision("d", "f", "shouting", "selection",
                 "native")
    with pytest.raises(ValueError):
        Decision("d", "f", "fast_react", "test",
                 "native")
    with pytest.raises(ValueError):
        Decision("d", "f", "fast_react", "selection",
                 "warp")
    with pytest.raises(ValueError):
        Decision("d", "f", "fast_react", "selection",
                 "native", outcome="shrug")
    with pytest.raises(ValueError):
        Decision("d", "f", "fast_react", "selection",
                 "native", reasoning_tokens=-1)
    with pytest.raises(ValueError):
        Decision("d", "f", "fast_react", "selection",
                 "native", reasoning_tokens=True)
    decision = Decision(
        "d", "f", "fast_react", "selection", "native",
        outcome="pass")
    with pytest.raises(ValueError):
        TempoBudgetRun("dup", [decision, decision])
    with pytest.raises(ValueError):
        TempoBudgetRun("empty", [])
    with pytest.raises(ValueError):
        TempoBudgetRun(
            "bad", [decision], default_policy="shouting")
    with pytest.raises(ValueError):
        TempoBudgetRun(
            "bad", [decision], claimed_pass_rate=1.5)
    with pytest.raises(ValueError):
        TempoBudgetRun(
            "bad", [decision], claimed_late_rate=-0.1)


def test_reasoning_denominator_is_recorded_only():
    decisions = []
    for policy in ("full_reasoning", "capped_reasoning"):
        for split in ("selection", "held_out"):
            for tempo in TEMPOS:
                for i in range(10):
                    decisions.append(Decision(
                        "%s-%s-%s-%02d"
                        % (policy, split, tempo, i),
                        "f", policy, split, tempo,
                        outcome="pass",
                        reasoning_tokens=(
                            100 if i < 5 else None)))
    receipt = audit_run(TempoBudgetRun("rec", decisions))
    pooled = receipt["pooled_selected_held_out"]
    assert pooled["reasoning_recorded_decisions"] == 20
    assert pooled["mean_reasoning_tokens"] == (
        pytest.approx(100.0))
