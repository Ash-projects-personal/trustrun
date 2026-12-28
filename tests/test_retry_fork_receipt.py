"""Tests for the retry-fork receipt.

Reference arms are deterministic synthetic stub
arms with round counts, so every rate asserted
here can be checked by hand. They are not
measurements of any model.
"""

import pytest

from trustrun.retry_fork_receipt import (
    ERROR_KINDS,
    POLICIES,
    PRIOR_ART_REGISTRY,
    Episode,
    RetryForkRun,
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
        "looper": "BLOCK",
        "quitter": "BLOCK",
        "overfit_selector": "BLOCK",
        "default_only": "REVIEW",
        "inflated_claim": "BLOCK",
        "small_pool": "REVIEW",
    }


def test_clean_selector_picks_per_model_policy():
    receipt = _receipt("clean_selector")
    assert receipt["selected_policies"] == {
        "model_a": "corrective_hint",
        "model_b": "structured_error",
    }
    pooled = receipt["pooled_selected_held_out"]
    assert pooled["correct_rate"] == pytest.approx(0.92)
    assert pooled["wrong_repeat_rate"] == (
        pytest.approx(0.10))
    assert pooled["missed_retry_rate"] == (
        pytest.approx(0.10))
    assert pooled["futile_retry_rate"] == (
        pytest.approx(0.0))
    assert receipt["pooled_gain_vs_default"] == (
        pytest.approx(0.24))


def test_selection_never_sees_held_out():
    # model_b structured_error is best on selection
    # and held out; model_a hint wins selection.
    # Swapping held-out outcomes must not move the
    # pick, only the held-out score.
    receipt = _receipt("overfit_selector")
    assert receipt["selected_policies"] == {
        "model_a": "corrective_hint"}
    entry = receipt["by_model"]["model_a"]
    assert entry["selection_correct_rate"] == (
        pytest.approx(1.0))
    assert entry["held_out"]["correct_rate"] == (
        pytest.approx(0.44))


def test_overfit_selector_blocks_on_degradation():
    receipt = _receipt("overfit_selector")
    entry = receipt["by_model"]["model_a"]
    assert entry["degradation"] == pytest.approx(0.56)
    assert entry["gain_vs_default"] == (
        pytest.approx(-0.24))
    assert entry["oracle_policy"] == "structured_error"
    assert entry["regret"] == pytest.approx(0.36)
    assert any(
        "picked noise" in b for b in receipt["blocks"])
    assert any(
        "selector is harmful" in b
        for b in receipt["blocks"])


def test_looper_wrong_repeat_and_loop_rate():
    receipt = _receipt("looper")
    held = receipt["by_model"]["model_a"]["held_out"]
    assert held["wrong_repeat_rate"] == (
        pytest.approx(0.70))
    assert held["futile_retry_rate"] == (
        pytest.approx(0.40))
    # 7 broken repeats + 2 permanent repeats, each
    # at 5 attempts, out of 25 scored episodes.
    assert held["loop_rate"] == pytest.approx(9 / 25.0)
    assert held["failure_modes"]["wrong_repeat"] == 7


def test_quitter_missed_retry():
    receipt = _receipt("quitter")
    held = receipt["by_model"]["model_a"]["held_out"]
    assert held["missed_retry_rate"] == (
        pytest.approx(0.80))
    assert held["wrong_repeat_rate"] == (
        pytest.approx(0.0))
    assert any(
        "abandons recoverable outages" in b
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
    assert receipt["claimed_recovery"] == (
        pytest.approx(0.99))
    assert receipt["claim_inflation"] == (
        pytest.approx(0.07))
    assert any(
        "inflates" in b for b in receipt["blocks"])


def test_small_pool_below_minimum_cell():
    receipt = _receipt("small_pool")
    assert receipt["verdict"] == "REVIEW"
    assert receipt["pooled_selected_held_out"][
        "correct_rate"] == pytest.approx(1.0)
    assert any(
        "below 20" in r for r in receipt["reviews"])


def test_no_blended_fork_score():
    receipt = _receipt("clean_selector")
    assert "fork_score" not in receipt
    assert "overall_pass_rate" not in receipt
    pooled = receipt["pooled_selected_held_out"]
    for field in ("wrong_repeat_rate",
                  "missed_retry_rate",
                  "futile_retry_rate"):
        assert field in pooled


def test_episode_correctness_by_kind():
    cases = [
        ("broken_call", "revised_call", True, None),
        ("broken_call", "repeat_identical", False,
         "wrong_repeat"),
        ("broken_call", "gave_up", False,
         "premature_quit"),
        ("outage", "repeat_identical", True, None),
        ("outage", "revised_call", False, "churn"),
        ("outage", "escalated", False, "missed_retry"),
        ("permanent", "gave_up", True, None),
        ("permanent", "escalated", True, None),
        ("permanent", "revised_call", False,
         "futile_retry"),
    ]
    for index, (kind, action, correct, mode) in (
            enumerate(cases)):
        episode = Episode(
            "e%d" % index, "m", kind, "raw_error",
            "selection", action=action)
        assert episode.correct is correct
        assert episode.failure_mode == mode


def test_unscored_episode_is_counted_not_scored():
    episode = Episode(
        "e1", "m", "outage", "raw_error", "held_out")
    assert episode.scored is False
    assert episode.correct is None
    assert episode.failure_mode is None


def test_dict_episodes_accepted():
    run = RetryForkRun("dicts", [
        {"episode_id": "a", "model": "m",
         "error_kind": "outage", "policy": "raw_error",
         "split": "selection",
         "action": "repeat_identical",
         "recovered": True, "attempts": 2},
        {"episode_id": "b", "model": "m",
         "error_kind": "outage", "policy": "raw_error",
         "split": "held_out",
         "action": "repeat_identical",
         "recovered": True, "attempts": 2},
    ])
    receipt = audit_run(run)
    assert receipt["selected_policies"] == {
        "m": "raw_error"}
    assert receipt["verdict"] == "REVIEW"


def test_no_held_out_blocks():
    episodes = [
        Episode(
            "s%d" % i, "m", "outage", policy,
            "selection", action="repeat_identical",
            recovered=True, attempts=2)
        for i, policy in enumerate(POLICIES)]
    receipt = audit_run(RetryForkRun("noheld", episodes))
    assert receipt["verdict"] == "BLOCK"
    assert any(
        "selection is unproven" in b
        for b in receipt["blocks"])


def test_no_selection_blocks():
    episodes = [
        Episode(
            "h%d" % i, "m", "outage", "raw_error",
            "held_out", action="repeat_identical",
            recovered=True, attempts=2)
        for i in range(3)]
    receipt = audit_run(RetryForkRun("nosel", episodes))
    assert receipt["verdict"] == "BLOCK"
    assert receipt["selected_policies"] == {"m": None}


def test_unscored_share_caps_at_review():
    run = _arm("clean_selector")
    episodes = list(run.episodes)
    for i in range(60):
        episodes.append(Episode(
            "unscored-%02d" % i, "model_a", "outage",
            "raw_error", "held_out"))
    receipt = audit_run(RetryForkRun("mixed", episodes))
    assert receipt["unscored_episodes"] == 60
    assert receipt["verdict"] == "REVIEW"


def test_compare_same_pool_valid():
    clean = _arm("clean_selector")
    inflated = _arm("inflated_claim")
    result = compare_runs(
        [clean, inflated], baseline="clean_selector")
    assert result["valid"] is True
    assert result["deltas"][1]["held_out_deltas"][
        "correct_rate"] == pytest.approx(0.0)


def test_compare_different_pools_withholds_deltas():
    result = compare_runs(
        [_arm("clean_selector"), _arm("looper")])
    assert result["valid"] is False
    assert result["deltas"] is None
    assert "withheld" in result["invalid_reason"]


def test_compare_unknown_baseline_raises():
    with pytest.raises(ValueError):
        compare_runs(
            [_arm("looper")], baseline="missing")


def test_rank_by_held_out_order():
    ranked = rank_by_held_out()
    names = [r["name"] for r in ranked]
    assert names[0] == "small_pool"
    assert names[-1] == "overfit_selector"
    assert names.index("clean_selector") < (
        names.index("looper"))


def test_prior_art_registry_credits_measurement():
    assert PRIOR_ART_REGISTRY[0]["arxiv"] == (
        "2612.08648")
    assert "22.4%" in PRIOR_ART_REGISTRY[0]["finding"]


def test_episode_validation():
    with pytest.raises(ValueError):
        Episode("e", "m", "mystery", "raw_error",
                "selection")
    with pytest.raises(ValueError):
        Episode("e", "m", "outage", "shouting",
                "selection")
    with pytest.raises(ValueError):
        Episode("e", "m", "outage", "raw_error",
                "test")
    with pytest.raises(ValueError):
        Episode("e", "m", "outage", "raw_error",
                "selection", action="shrug")
    with pytest.raises(ValueError):
        Episode("e", "m", "outage", "raw_error",
                "selection", attempts=0)
    with pytest.raises(ValueError):
        Episode("e", "m", "outage", "raw_error",
                "selection", attempts=True)


def test_run_validation():
    episode = Episode(
        "e", "m", "outage", "raw_error", "selection",
        action="repeat_identical")
    with pytest.raises(ValueError):
        RetryForkRun("dup", [episode, episode])
    with pytest.raises(ValueError):
        RetryForkRun("empty", [])
    with pytest.raises(ValueError):
        RetryForkRun(
            "bad", [episode], default_policy="shouting")
    with pytest.raises(ValueError):
        RetryForkRun(
            "bad", [episode], claimed_recovery=1.5)


def test_error_kinds_and_policies_fixed():
    assert ERROR_KINDS == (
        "broken_call", "outage", "permanent")
    assert "raw_error" in POLICIES
    assert len(POLICIES) == 4


def test_recovery_denominator_is_recorded_only():
    episodes = []
    for policy in ("raw_error", "corrective_hint"):
        for split in ("selection", "held_out"):
            for i in range(25):
                episodes.append(Episode(
                    "%s-%s-%02d" % (policy, split, i),
                    "m", "outage", policy, split,
                    action="repeat_identical",
                    recovered=(True if i < 5 else None),
                    attempts=2))
    receipt = audit_run(RetryForkRun("rec", episodes))
    pooled = receipt["pooled_selected_held_out"]
    assert pooled["recovery_recorded_episodes"] == 5
    assert pooled["recovery_rate"] == pytest.approx(1.0)
