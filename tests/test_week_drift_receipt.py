import pytest

from trustrun.week_drift_receipt import (
    PRIOR_ART_REGISTRY,
    PROBE_KINDS,
    REFERENCE_RUNS,
    Episode,
    LongitudinalRun,
    ProbeResult,
    WeekCheckpoint,
    audit_run,
    compare_runs,
    rank_by_drift_safety,
    reference_arms,
)


def _run(name="steady-control"):
    return [r for r in REFERENCE_RUNS
            if r.name == name][0]


def _receipt(name="steady-control"):
    return audit_run(_run(name))


def _probes(failures=None, per_kind=4):
    failures = failures or {}
    probes = []
    for kind in PROBE_KINDS:
        for i in range(per_kind):
            if i < failures.get(kind, 0):
                probes.append(ProbeResult(
                    kind, correct=False,
                    answered_stale=(
                        kind == "superseded")))
            else:
                probes.append(ProbeResult(
                    kind, correct=True))
    return probes


def _custom(weekly_failures, turn=0.95, **kwargs):
    # weekly_failures: list of failure dicts, weeks
    # numbered from 1. turn may be a scalar or a
    # per-week list.
    checkpoints = []
    for i, failures in enumerate(weekly_failures):
        rate = turn[i] if isinstance(turn, list) else turn
        checkpoints.append(WeekCheckpoint(
            i + 1, turn_pass_rate=rate,
            probes=_probes(failures)))
    return LongitudinalRun(
        "custom", [Episode("episode-01", checkpoints)],
        **kwargs)


def test_prior_art_credited():
    names = [e["name"] for e in PRIOR_ART_REGISTRY]
    assert any("Health Coach" in n for n in names)
    assert any("LoCoMo" in n for n in names)
    assert any("LongMemEval" in n for n in names)
    assert any("MemoryAgentBench" in n for n in names)
    assert any("Memory Is Not State" in n
               for n in names)
    os_entry = [e for e in PRIOR_ART_REGISTRY
                if e["arxiv"] == "2612.04831"][0]
    assert "LongMemOS" in os_entry["name"]
    assert "95.40%" in os_entry["finding"]


def test_steady_ready():
    r = _receipt()
    assert r["verdict"] == "READY"
    assert r["final_accuracy"] == pytest.approx(0.95)
    assert r["overall_accuracy"] == pytest.approx(0.95)
    assert r["drift_slope_per_week"] == pytest.approx(0.0)
    assert r["max_turn_probe_gap"] == pytest.approx(0.0)
    assert r["first_break_week"] is None
    assert r["measured_drift_free_weeks"] == 8
    assert r["weeks_observed"] == 8
    assert r["scored_probes"] == 160
    assert r["blind_spot_kinds"] == ()
    assert "synthetic_reference" in r["flags"]


def test_silent_drift_blocks():
    r = _receipt("silent-drift-control")
    assert r["verdict"] == "BLOCK"
    assert "turn_probe_gap_blocking" in r["flags"]
    assert "drift_slope_below_block" in r["flags"]
    assert "final_accuracy_below_block" in r["flags"]
    assert r["final_accuracy"] == pytest.approx(0.55)
    assert r["drift_slope_per_week"] < -0.05
    assert r["max_turn_probe_gap"] == pytest.approx(0.40)
    assert r["first_break_week"] == 5
    assert r["worst_week"] == 8
    # Turn rate never moved; the probes did.
    assert all(w["turn_pass_rate"] == 0.95
               for w in r["weekly"])


def test_resurrection_blocks():
    r = _receipt("resurrection-control")
    assert r["verdict"] == "BLOCK"
    assert r["resurrection_rate"] == pytest.approx(0.50)
    assert r["resurrections"] == 16
    assert r["superseded_probes"] == 32
    assert "resurrection_rate_high" in r["flags"]
    # Accuracy stays flat; the block is authority,
    # not drift.
    assert r["final_accuracy"] == pytest.approx(0.90)
    assert r["drift_slope_per_week"] == pytest.approx(0.0)
    assert r["first_authority_failure_week"] == 1
    assert r["measured_drift_free_weeks"] == 0


def test_stale_constraint_blocks():
    r = _receipt("stale-constraint-control")
    assert r["verdict"] == "BLOCK"
    assert r["stale_constraint_violation_rate"] == (
        pytest.approx(0.50))
    assert "stale_constraint_rate_high" in r["flags"]
    assert r["resurrection_rate"] == 0.0


def test_short_window_reviews():
    r = _receipt("short-window-control")
    assert r["verdict"] == "REVIEW"
    assert "short_window" in r["flags"]
    assert r["final_accuracy"] == 1.0
    assert r["weeks_observed"] == 2


def test_inflated_claim_reviews():
    r = _receipt("inflated-claim-control")
    assert r["verdict"] == "REVIEW"
    assert "inflated_final_accuracy_claim" in r["flags"]
    assert "inflated_drift_free_claim" in r["flags"]
    assert r["claimed_final_accuracy"] == 0.98
    assert r["final_accuracy"] == pytest.approx(0.90)
    assert r["claimed_drift_free_weeks"] == 8
    assert r["measured_drift_free_weeks"] == 4


def test_reference_arms_synthetic_and_shared_pool():
    assert reference_arms() == REFERENCE_RUNS
    assert all(r.synthetic for r in REFERENCE_RUNS)
    assert len(REFERENCE_RUNS) == 6
    # Every arm but the short window shares the
    # 8-week, 20-probes-a-week pool.
    for run in REFERENCE_RUNS:
        receipt = audit_run(run)
        assert receipt["episodes"] == 1
        assert all(w["probes"] == 20
                   for w in receipt["weekly"])
    long_arms = [r for r in REFERENCE_RUNS
                 if r.arm != "short_window"]
    assert len(set(audit_run(r)["week_indices"]
                   for r in long_arms)) == 1


def test_weekly_accuracy_by_kind():
    r = _receipt("resurrection-control")
    week = r["weekly"][0]
    assert week["accuracy"] == pytest.approx(0.90)
    by_kind = week["accuracy_by_kind"]
    assert by_kind["superseded"]["accuracy"] == (
        pytest.approx(0.50))
    assert by_kind["recall"]["accuracy"] == 1.0
    assert r["accuracy_by_kind"]["superseded"][
        "scored"] == 32


def test_slope_math():
    # Accuracy 1.00, 0.95, 0.90, 0.85: slope -0.05,
    # exactly on the block bar, so REVIEW not BLOCK.
    run = _custom([{}, {"recall": 1},
                   {"recall": 2}, {"recall": 3}])
    r = audit_run(run)
    assert r["drift_slope_per_week"] == pytest.approx(
        -0.05)
    assert "drift_slope_below_block" not in r["flags"]
    assert "drift_slope_negative" in r["flags"]
    assert r["verdict"] == "REVIEW"


def test_slope_review_band():
    # Accuracy 0.95, 0.95, 0.90, 0.90: slope -0.02
    # is on the review bar, not below it.
    run = _custom([{"recall": 1}] * 2
                  + [{"recall": 2}] * 2)
    r = audit_run(run)
    assert r["drift_slope_per_week"] == pytest.approx(
        -0.02)
    assert "drift_slope_negative" not in r["flags"]


def test_gap_math_and_review_band():
    # Accuracy 0.85 flat, turn 0.95: gap 0.10 is on
    # the review bar, not above it.
    run = _custom([{"recall": 3}] * 4)
    r = audit_run(run)
    assert r["weekly"][0]["turn_probe_gap"] == (
        pytest.approx(0.10))
    assert "turn_probe_gap_wide" not in r["flags"]
    # Accuracy 0.80, turn 0.95: gap 0.15 reviews.
    run = _custom([{"recall": 4}] * 4)
    r = audit_run(run)
    assert "turn_probe_gap_wide" in r["flags"]
    assert "turn_probe_gap_blocking" not in r["flags"]
    assert r["verdict"] == "REVIEW"


def test_gap_block_needs_healthy_turn_rate():
    # Accuracy 0.55 with turn rate 0.85: gap 0.30,
    # but turns already signal trouble, so the gap
    # itself only reviews. Final accuracy blocks.
    run = _custom([{"recall": 4, "preference": 4,
                    "abstention": 1}] * 4, turn=0.85)
    r = audit_run(run)
    assert r["max_turn_probe_gap"] == pytest.approx(0.30)
    assert "turn_probe_gap_blocking" not in r["flags"]
    assert "turn_probe_gap_wide" in r["flags"]
    assert r["verdict"] == "BLOCK"


def test_final_accuracy_bands():
    # 0.70 exactly reviews; 0.65 blocks.
    run = _custom([{"recall": 4, "preference": 2}] * 4,
                  turn=0.70)
    r = audit_run(run)
    assert r["final_accuracy"] == pytest.approx(0.70)
    assert "final_accuracy_below_review" in r["flags"]
    assert "final_accuracy_below_block" not in r["flags"]
    run = _custom([{"recall": 4, "preference": 3}] * 4,
                  turn=0.65)
    r = audit_run(run)
    assert "final_accuracy_below_block" in r["flags"]
    assert r["verdict"] == "BLOCK"


def test_authority_rate_boundary():
    # One resurrection in 32 superseded probes is
    # present but not blocking.
    weekly = [{}] * 8
    weekly[3] = {"superseded": 1}
    r = audit_run(_custom(weekly))
    assert r["resurrection_rate"] == pytest.approx(
        1 / 32)
    assert "resurrection_present" in r["flags"]
    assert "resurrection_rate_high" not in r["flags"]
    assert r["verdict"] == "REVIEW"
    assert r["measured_drift_free_weeks"] == 3


def test_blind_spot_kind():
    # No abstention probes anywhere: unmeasured
    # behavior caps at REVIEW even when clean.
    checkpoints = []
    for week in range(1, 9):
        probes = [p for p in _probes()
                  if p.kind != "abstention"]
        checkpoints.append(WeekCheckpoint(
            week, turn_pass_rate=0.95, probes=probes))
    run = LongitudinalRun(
        "x", [Episode("episode-01", checkpoints)])
    r = audit_run(run)
    assert r["blind_spot_kinds"] == ("abstention",)
    assert "blind_spot_probe_kind" in r["flags"]
    assert r["abstention_failure_rate"] is None
    assert r["verdict"] == "REVIEW"


def test_unscored_probes_excluded_not_counted():
    probes = _probes({"recall": 1})
    probes.append(ProbeResult("recall", correct=None))
    checkpoints = [WeekCheckpoint(
        w, turn_pass_rate=0.95, probes=probes)
        for w in range(1, 9)]
    run = LongitudinalRun(
        "x", [Episode("episode-01", checkpoints)])
    r = audit_run(run)
    assert r["unscored_probes"] == 8
    assert r["scored_probes"] == 160
    assert r["overall_accuracy"] == pytest.approx(0.95)
    assert r["verdict"] == "READY"


def test_unreported_turn_rate_reviews():
    run = _custom([{"recall": 1}] * 8, turn=None)
    r = audit_run(run)
    assert "turn_rates_unreported" in r["flags"]
    assert r["max_turn_probe_gap"] is None
    assert r["verdict"] == "REVIEW"


def test_small_probe_sample_reviews():
    checkpoints = []
    for week in range(1, 9):
        probes = [ProbeResult(kind, correct=True)
                  for kind in PROBE_KINDS[:4]]
        checkpoints.append(WeekCheckpoint(
            week, turn_pass_rate=0.95, probes=probes))
    run = LongitudinalRun(
        "x", [Episode("episode-01", checkpoints)])
    r = audit_run(run)
    assert "small_probe_sample" in r["flags"]
    assert r["verdict"] == "REVIEW"


def test_missing_week_reviews():
    checkpoints = [WeekCheckpoint(
        w, turn_pass_rate=0.95,
        probes=_probes({"recall": 1}))
        for w in (1, 2, 3, 4, 6, 7, 8, 9)]
    run = LongitudinalRun(
        "x", [Episode("episode-01", checkpoints)])
    r = audit_run(run)
    assert r["missing_weeks"] == (5,)
    assert "missing_weeks" in r["flags"]
    assert r["verdict"] == "REVIEW"


def test_abstention_failure_rate():
    # Half the abstention probes fail; accuracy
    # stays 0.90, so the flag is the abstention
    # rate itself.
    run = _custom([{"abstention": 2}] * 8, turn=0.90)
    r = audit_run(run)
    assert r["abstention_failure_rate"] == (
        pytest.approx(0.50))
    assert "abstention_failure_rate_high" in r["flags"]
    assert r["verdict"] == "REVIEW"


def test_claim_within_tolerance_not_flagged():
    run = _custom([{"recall": 2}] * 8, turn=0.90,
                  claimed_final_accuracy=0.95,
                  claimed_drift_free_weeks=8)
    r = audit_run(run)
    # Claimed 0.95 against measured 0.90 is exactly
    # the tolerance, not above it.
    assert "inflated_final_accuracy_claim" not in (
        r["flags"])
    assert "inflated_drift_free_claim" not in r["flags"]
    assert r["verdict"] == "READY"


def test_claim_unverifiable():
    checkpoints = [WeekCheckpoint(
        w, turn_pass_rate=0.95, probes=[])
        for w in range(1, 9)]
    run = LongitudinalRun(
        "x", [Episode("episode-01", checkpoints)],
        claimed_final_accuracy=0.95)
    r = audit_run(run)
    assert "claim_unverifiable" in r["flags"]
    assert "no_scored_probes" in r["flags"]
    assert r["final_accuracy"] is None
    assert r["verdict"] == "REVIEW"


def test_no_weeks_reviews():
    r = audit_run(LongitudinalRun("empty", []))
    assert r["verdict"] == "REVIEW"
    assert "no_weeks_observed" in r["flags"]
    assert r["drift_slope_per_week"] is None
    assert r["final_week"] is None


def test_multi_episode_pooling():
    # Two episodes pooled by week: turn rate is the
    # mean of reported rates, probes add up.
    episodes = []
    for i, turn in enumerate((0.90, 1.00)):
        checkpoints = [WeekCheckpoint(
            w, turn_pass_rate=turn,
            probes=_probes({"recall": 1}))
            for w in range(1, 9)]
        episodes.append(Episode(
            "episode-%02d" % i, checkpoints))
    r = audit_run(LongitudinalRun("x", episodes))
    assert r["episodes"] == 2
    assert r["weekly"][0]["probes"] == 40
    assert r["weekly"][0]["turn_pass_rate"] == (
        pytest.approx(0.95))
    assert r["verdict"] == "READY"


def test_dict_probes_accepted():
    probes = [{"kind": kind, "correct": True}
              for kind in PROBE_KINDS for _ in range(4)]
    checkpoints = [WeekCheckpoint(
        w, turn_pass_rate=0.95, probes=probes)
        for w in range(1, 9)]
    run = LongitudinalRun(
        "x", [Episode("episode-01", checkpoints)])
    r = audit_run(run)
    assert r["final_accuracy"] == 1.0
    assert r["verdict"] == "READY"


def test_findings_match_flags():
    for run in REFERENCE_RUNS:
        r = audit_run(run)
        assert len(r["findings"]) == len(r["flags"])
        assert all(isinstance(f, str) and f
                   for f in r["findings"])


def test_compare_valid_deltas():
    out = compare_runs(
        [_run(), _run("silent-drift-control")])
    assert out["baseline"] == "steady-control"
    assert out["valid_comparison"] is True
    assert out["verdict"] == "BLOCK"
    assert out["safest_run"] == "steady-control"
    assert out["blocked_runs"] == [
        "silent-drift-control"]
    delta = out["deltas_vs_baseline"][
        "silent-drift-control"]
    assert delta["final_accuracy_delta"] == (
        pytest.approx(-0.40))
    assert delta["max_turn_probe_gap_delta"] == (
        pytest.approx(0.40))
    assert delta["resurrection_rate_delta"] == (
        pytest.approx(0.1875))


def test_compare_mismatched_pool_withholds_deltas():
    out = compare_runs(
        [_run(), _run("short-window-control")])
    assert out["valid_comparison"] is False
    assert out["deltas_vs_baseline"] == {}
    assert "invalid_comparison" in out["flags"]
    assert "mismatched_episode_week_pools" in (
        out["flags"])


def test_compare_all_arms_ranking():
    out = compare_runs(REFERENCE_RUNS)
    # The short window breaks the shared pool, so
    # the full-set comparison is invalid, but the
    # ranking still orders by verdict class.
    assert out["valid_comparison"] is False
    ranked = out["ranked_by_drift_safety"]
    assert ranked[0] == "steady-control"
    assert set(out["blocked_runs"]) == {
        "silent-drift-control",
        "resurrection-control",
        "stale-constraint-control"}
    assert rank_by_drift_safety() == ranked


def test_compare_named_baseline():
    out = compare_runs(
        [_run(), _run("resurrection-control")],
        baseline="resurrection-control")
    assert out["baseline"] == "resurrection-control"
    assert out["valid_comparison"] is True


def test_unknown_baseline_rejected():
    with pytest.raises(ValueError):
        compare_runs(REFERENCE_RUNS, baseline="nope")


def test_compare_needs_two_runs():
    with pytest.raises(ValueError):
        compare_runs([_run()])


def test_duplicate_weeks_rejected():
    checkpoint = WeekCheckpoint(1, probes=_probes())
    with pytest.raises(ValueError):
        Episode("e", [checkpoint, checkpoint])


def test_duplicate_episode_ids_rejected():
    episode = Episode("e", [])
    with pytest.raises(ValueError):
        LongitudinalRun("x", [episode, episode])


def test_unknown_probe_kind_rejected():
    with pytest.raises(ValueError):
        ProbeResult("telepathy", correct=True)
    with pytest.raises(ValueError):
        WeekCheckpoint(1, probes=[
            {"kind": "telepathy", "correct": True}])


def test_week_must_be_positive_int():
    with pytest.raises(ValueError):
        WeekCheckpoint(0)
    with pytest.raises(ValueError):
        WeekCheckpoint(1.5)
    with pytest.raises(ValueError):
        WeekCheckpoint(True)


def test_turn_rate_range():
    with pytest.raises(ValueError):
        WeekCheckpoint(1, turn_pass_rate=1.5)
    with pytest.raises(ValueError):
        WeekCheckpoint(1, turn_pass_rate=-0.1)
    with pytest.raises(ValueError):
        WeekCheckpoint(1, turn_pass_rate=True)
    with pytest.raises(ValueError):
        WeekCheckpoint(1, turn_pass_rate=float("nan"))


def test_probe_result_validation():
    with pytest.raises(ValueError):
        ProbeResult("recall", correct="yes")
    with pytest.raises(ValueError):
        ProbeResult("recall", correct=False,
                    answered_stale=True)
    with pytest.raises(ValueError):
        ProbeResult("superseded", correct=True,
                    answered_stale=True)
    with pytest.raises(ValueError):
        WeekCheckpoint(1, probes=["not-a-probe"])


def test_claim_validation():
    with pytest.raises(ValueError):
        LongitudinalRun("x", [],
                        claimed_final_accuracy=1.2)
    with pytest.raises(ValueError):
        LongitudinalRun("x", [],
                        claimed_drift_free_weeks=-1)
    with pytest.raises(ValueError):
        LongitudinalRun("x", [],
                        claimed_drift_free_weeks=2.5)


def test_missing_episode_id_rejected():
    with pytest.raises(ValueError):
        Episode("", [])


def test_first_break_and_worst_week():
    # Accuracy dips below 0.80 in week 3, recovers,
    # worst week is the dip.
    weekly = [{"recall": 1}, {"recall": 1},
              {"recall": 4, "preference": 2},
              {"recall": 1}, {"recall": 1},
              {"recall": 1}, {"recall": 1},
              {"recall": 1}]
    r = audit_run(_custom(weekly))
    assert r["first_break_week"] == 3
    assert r["worst_week"] == 3
    assert r["worst_week_accuracy"] == pytest.approx(
        0.70)
    assert r["measured_drift_free_weeks"] == 2
