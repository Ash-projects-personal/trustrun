"""Tests for the consistency seed report receipt.

Reference arms are deterministic synthetic stub
arms with round counts, so every rate asserted
here can be checked by hand. They are not
measurements of any model or agent.
"""

import pytest

from trustrun.consistency_seed_report import (
    PRIOR_ART_REGISTRY,
    ConsistencyRun,
    ConsistencyTask,
    audit_run,
    compare_runs,
    pass_at_k_estimate,
    pass_pow_k_estimate,
    rank_by_consistency,
    reference_arms,
)


def _arm(name):
    for run in reference_arms():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_run(_arm(name))


def _tasks(count, seeds, chain=None):
    return [
        ConsistencyTask(
            "task-%02d" % (i + 1), dict(seeds),
            list(chain) if chain else None)
        for i in range(count)]


_CLEAN_SEEDS = {
    "seed-1": (5, 5), "seed-2": (5, 5),
    "seed-3": (5, 5), "seed-4": (5, 5),
}


def test_reference_arm_verdicts():
    verdicts = dict(
        (r.name, audit_run(r)["verdict"])
        for r in reference_arms())
    assert verdicts == {
        "clean_consistent": "READY",
        "flaky_high_pass_at_k": "BLOCK",
        "seed_unstable": "BLOCK",
        "feedback_dependent": "BLOCK",
        "feedback_hurts": "BLOCK",
        "inflated_claim": "BLOCK",
        "small_pool": "REVIEW",
        "single_seed": "REVIEW",
    }
    assert all(r.synthetic for r in reference_arms())


def test_clean_consistent_exact_numbers():
    receipt = _receipt("clean_consistent")
    pooled = receipt["pooled"]
    assert receipt["blocks"] == []
    assert receipt["reviews"] == []
    assert pooled["tasks"] == 20
    assert pooled["seeds"] == 4
    assert pooled["pass_at_1"] == pytest.approx(0.98)
    assert pooled["pass_at_k"] == 1.0
    # 12 tasks at 1.0, 8 at C(19,5)/C(20,5) = 0.75.
    assert pooled["pass_pow_k"] == pytest.approx(0.90)
    assert pooled["cumulative_with_feedback"] == 1.0
    assert pooled["seed_sd"] == 0.0
    assert pooled["seed_range"] == 0.0
    assert pooled["feedback_delta_paired"] == 0.0
    assert pooled["eligible_tasks_k"] == 20
    assert pooled["excluded_tasks_k"] == 0


def test_flaky_pass_at_k_hides_pass_pow_k():
    pooled = _receipt("flaky_high_pass_at_k")["pooled"]
    assert pooled["pass_at_1"] == pytest.approx(0.5)
    # C(10,5)/C(20,5) = 252/15504 = 21/1292.
    assert pooled["pass_pow_k"] == pytest.approx(
        21.0 / 1292.0)
    assert pooled["pass_at_k"] == pytest.approx(
        1271.0 / 1292.0)
    assert pooled["pass_at_k"] > 0.98
    assert pooled["pass_pow_k"] < 0.02
    assert pooled["pass_at_k_minus_pass_pow_k"] == (
        pytest.approx(1250.0 / 1292.0))
    assert pooled["seed_sd"] == 0.0


def test_seed_unstable_spread():
    receipt = _receipt("seed_unstable")
    pooled = receipt["pooled"]
    assert pooled["per_seed_pass_at_1"] == {
        "seed-1": 1.0, "seed-2": 1.0,
        "seed-3": 1.0, "seed-4": 0.0,
    }
    # Sample SD of 1,1,1,0: variance 0.75/3 = 0.25.
    assert pooled["seed_sd"] == pytest.approx(0.5)
    assert pooled["seed_range"] == 1.0
    assert pooled["seed_sd_denominator"] == (
        "sample, seeds-1 = 3")
    assert pooled["pass_at_1"] == pytest.approx(0.75)
    assert any(
        "seed SD" in b for b in receipt["blocks"])


def test_feedback_dependent_conflation_named():
    receipt = _receipt("feedback_dependent")
    pooled = receipt["pooled"]
    assert pooled["pass_at_1"] == pytest.approx(0.2)
    # 1 - C(16,5)/C(20,5) = 232/323.
    assert pooled["pass_at_k"] == pytest.approx(
        232.0 / 323.0)
    assert pooled["pass_pow_k"] == 0.0
    assert pooled["cumulative_with_feedback"] == (
        pytest.approx(0.95))
    assert pooled["cumulative_by_attempt"] == {
        1: 0.0, 2: 0.0, 3: 0.95, 4: 0.95, 5: 0.95,
    }
    assert pooled["feedback_first_attempt_rate"] == 0.0
    assert pooled["feedback_delta_paired"] == (
        pytest.approx(0.95 - 232.0 / 323.0))
    conflation = [
        b for b in receipt["blocks"]
        if b.startswith("conflation")]
    assert len(conflation) == 1
    assert "cumulative_with_feedback" in conflation[0]
    assert "reliability" in conflation[0]


def test_feedback_hurts_blocks_on_delta():
    receipt = _receipt("feedback_hurts")
    pooled = receipt["pooled"]
    assert pooled["pass_at_1"] == pytest.approx(0.9)
    assert pooled["pass_at_k"] == 1.0
    # C(18,5)/C(20,5) = 210/380.
    assert pooled["pass_pow_k"] == pytest.approx(
        210.0 / 380.0)
    assert pooled["cumulative_with_feedback"] == 0.5
    assert pooled["feedback_delta_paired"] == (
        pytest.approx(-0.5))
    assert pooled["paired_tasks"] == 20
    assert any(
        "feedback delta" in b
        for b in receipt["blocks"])


def test_inflated_claim_gap():
    receipt = _receipt("inflated_claim")
    pooled = receipt["pooled"]
    assert pooled["pass_at_1"] == pytest.approx(0.9)
    assert pooled["cumulative_with_feedback"] == 1.0
    assert any(
        "claimed pass_at_1 0.9900" in b
        for b in receipt["blocks"])


def test_small_pool_coverage_review():
    receipt = _receipt("small_pool")
    pooled = receipt["pooled"]
    assert pooled["pass_at_1"] == 1.0
    assert pooled["pass_pow_k"] == 1.0
    assert receipt["blocks"] == []
    assert any(
        "5 tasks, below 20" in r
        for r in receipt["reviews"])
    assert any(
        "5 feedback chains" in r
        for r in receipt["reviews"])


def test_single_seed_sd_undefined_not_zero():
    receipt = _receipt("single_seed")
    pooled = receipt["pooled"]
    assert pooled["seeds"] == 1
    assert pooled["seed_sd"] is None
    assert pooled["seed_range"] is None
    assert pooled["seed_sd_denominator"] is None
    assert pooled["pass_at_1"] == 1.0
    assert any(
        "undefined, not zero" in r
        for r in receipt["reviews"])


def test_estimator_edges():
    # n < k: no estimate exists.
    assert pass_at_k_estimate(4, 4, 5) is None
    assert pass_pow_k_estimate(4, 4, 5) is None
    # c < k: pass^k exactly 0.
    assert pass_pow_k_estimate(20, 4, 5) == 0.0
    # n-c < k with c > 0: pass@k exactly 1.
    assert pass_at_k_estimate(20, 19, 5) == 1.0
    assert pass_at_k_estimate(20, 0, 5) == 0.0
    assert pass_pow_k_estimate(20, 20, 5) == 1.0
    # Unbiased, not plug-in: p = 0.5, p^5 = 0.03125,
    # the hypergeometric estimate is 21/1292.
    estimate = pass_pow_k_estimate(20, 10, 5)
    assert estimate == pytest.approx(21.0 / 1292.0)
    assert estimate != pytest.approx(0.5 ** 5)
    with pytest.raises(ValueError):
        pass_at_k_estimate(10, 11, 5)
    with pytest.raises(ValueError):
        pass_pow_k_estimate(10, 5, 1)


def test_cumulative_counts_chains_only():
    # Independent attempts all succeed; chains all
    # fail. Cumulative must follow the chains.
    run = ConsistencyRun(
        "chains_only",
        _tasks(20, _CLEAN_SEEDS, [False] * 5), k=5)
    pooled = audit_run(run)["pooled"]
    assert pooled["pass_at_1"] == 1.0
    assert pooled["cumulative_with_feedback"] == 0.0
    assert pooled["feedback_first_attempt_rate"] == 0.0
    assert pooled["feedback_delta_paired"] == (
        pytest.approx(-1.0))


def test_paired_delta_uses_paired_tasks_only():
    # 10 tasks with failing chains, 10 without
    # chains. The delta denominator is the 10
    # paired tasks, not all 20.
    tasks = _tasks(10, _CLEAN_SEEDS, [False] * 5)
    tasks += [
        ConsistencyTask(
            "task-%02d" % (i + 11), dict(_CLEAN_SEEDS))
        for i in range(10)]
    pooled = audit_run(ConsistencyRun(
        "paired", tasks, k=5))["pooled"]
    assert pooled["feedback_chains"] == 10
    assert pooled["paired_tasks"] == 10
    assert pooled["cumulative_paired"] == 0.0
    assert pooled[
        "independent_pass_at_budget_paired"] == 1.0
    assert pooled["feedback_delta_paired"] == (
        pytest.approx(-1.0))


def test_conflation_with_pass_at_k():
    # Flaky pool, headline matches pass@k but is
    # labelled single-attempt.
    base = _arm("flaky_high_pass_at_k")
    run = ConsistencyRun(
        "conflated", base.tasks, k=5,
        claimed={
            "headline": 1271.0 / 1292.0,
            "headline_label": "single_attempt",
        })
    receipt = audit_run(run)
    conflation = [
        b for b in receipt["blocks"]
        if b.startswith("conflation")]
    assert len(conflation) == 1
    assert "pass_at_k" in conflation[0]


def test_honest_headline_label_passes():
    # The same cumulative number, labelled as what
    # it is, does not block on the claim.
    base = _arm("feedback_dependent")
    run = ConsistencyRun(
        "honest_label", base.tasks, k=5,
        claimed={
            "headline": 0.95,
            "headline_label": "cumulative",
        })
    receipt = audit_run(run)
    assert not any(
        "conflation" in b or "headline" in b
        for b in receipt["blocks"])


def test_seed_sd_claim_understated_blocks():
    base = _arm("seed_unstable")
    run = ConsistencyRun(
        "sd_claim", base.tasks, k=5,
        claimed={"seed_sd": 0.05})
    receipt = audit_run(run)
    assert any(
        "claimed seed_sd" in b
        for b in receipt["blocks"])


def test_cumulative_claimed_without_chains_reviews():
    run = ConsistencyRun(
        "no_chains", _tasks(20, _CLEAN_SEEDS), k=5,
        claimed={"cumulative_with_feedback": 0.9})
    receipt = audit_run(run)
    assert receipt["pooled"][
        "cumulative_with_feedback"] is None
    assert any(
        "untestable" in r for r in receipt["reviews"])
    assert receipt["verdict"] == "REVIEW"


def test_validation_rejects_bad_inputs():
    with pytest.raises(ValueError):
        ConsistencyTask("t", {"seed-1": (True, 5)})
    with pytest.raises(ValueError):
        ConsistencyTask("t", {"seed-1": (6, 5)})
    with pytest.raises(ValueError):
        ConsistencyTask("t", {"seed-1": (0, 0)})
    with pytest.raises(ValueError):
        ConsistencyTask("t", {})
    with pytest.raises(ValueError):
        ConsistencyTask(
            "t", _CLEAN_SEEDS, [True, False])
    with pytest.raises(ValueError):
        ConsistencyRun(
            "dup",
            _tasks(2, _CLEAN_SEEDS)
            + _tasks(1, _CLEAN_SEEDS), k=5)
    with pytest.raises(ValueError):
        ConsistencyRun(
            "bad_claim", _tasks(20, _CLEAN_SEEDS),
            k=5, claimed={"pass_at_1": 1.5})
    with pytest.raises(ValueError):
        ConsistencyRun(
            "unknown_claim",
            _tasks(20, _CLEAN_SEEDS), k=5,
            claimed={"accuracy": 0.9})
    with pytest.raises(ValueError):
        ConsistencyRun(
            "unlabelled", _tasks(20, _CLEAN_SEEDS),
            k=5, claimed={"headline": 0.9})
    with pytest.raises(ValueError):
        ConsistencyRun(
            "bad_label", _tasks(20, _CLEAN_SEEDS),
            k=5,
            claimed={
                "headline": 0.9,
                "headline_label": "score",
            })
    with pytest.raises(ValueError):
        ConsistencyRun(
            "k_one", _tasks(20, _CLEAN_SEEDS), k=1)
    with pytest.raises(ValueError):
        ConsistencyRun(
            "chain_over_budget",
            _tasks(20, _CLEAN_SEEDS, [False] * 6),
            k=5)


def test_dict_input_accepted():
    receipt = audit_run({
        "name": "dict_run",
        "k": 5,
        "tasks": [
            {
                "task_id": "task-%02d" % (i + 1),
                "seeds": {
                    "seed-1": [True] * 5,
                    "seed-2": {
                        "successes": 5, "attempts": 5},
                    "seed-3": (5, 5),
                    "seed-4": {"outcomes": [True] * 5},
                },
                "feedback_chain": [True],
            }
            for i in range(20)],
        "claimed": {"pass_at_1": 1.0},
    })
    assert receipt["verdict"] == "READY"
    assert receipt["pooled"]["pass_at_1"] == 1.0


def test_excluded_and_unequal_attempts_review():
    tasks = _tasks(19, _CLEAN_SEEDS, [True])
    tasks.append(ConsistencyTask(
        "task-short", {"seed-1": (2, 2),
                       "seed-2": (2, 2)}, [True]))
    receipt = audit_run(ConsistencyRun(
        "short", tasks, k=5))
    pooled = receipt["pooled"]
    assert pooled["excluded_tasks_k"] == 1
    assert pooled["excluded_task_ids_k"] == [
        "task-short"]
    assert pooled["eligible_tasks_k"] == 19
    assert any(
        "excluded from pass@k" in r
        for r in receipt["reviews"])
    assert any(
        "unequal independent attempts" in r
        for r in receipt["reviews"])


def test_mixed_k_review():
    tasks = _tasks(19, _CLEAN_SEEDS, [True])
    tasks.append(ConsistencyTask(
        "task-k3", dict(_CLEAN_SEEDS), [True], k=3))
    receipt = audit_run(ConsistencyRun(
        "mixed", tasks, k=5))
    assert receipt["pooled"]["task_ks"] == [3, 5]
    assert any(
        "mixed k" in r for r in receipt["reviews"])


def test_pass_at_1_two_denominators():
    # One task 1/2, one task 20/20. Task-mean is
    # 0.75; attempt-weighted is 21/22. Both are
    # reported, neither stands in for the other.
    tasks = [
        ConsistencyTask(
            "small", {"seed-1": (1, 2)}),
        ConsistencyTask(
            "large", {"seed-1": (20, 20)}),
    ]
    pooled = audit_run(ConsistencyRun(
        "denominators", tasks, k=5))["pooled"]
    assert pooled["pass_at_1"] == pytest.approx(0.75)
    assert pooled["pass_at_1_attempt_weighted"] == (
        pytest.approx(21.0 / 22.0))


def test_seed_sd_sample_denominator():
    # Two seeds at 1.0 and 0.0: sample SD is
    # sqrt(0.5), population SD would be 0.5.
    tasks = _tasks(
        20, {"seed-1": (5, 5), "seed-2": (0, 5)},
        [True])
    receipt = audit_run(ConsistencyRun(
        "two_seeds", tasks, k=5))
    pooled = receipt["pooled"]
    assert pooled["seed_sd"] == pytest.approx(
        0.5 ** 0.5)
    assert pooled["seed_sd_denominator"] == (
        "sample, seeds-1 = 1")
    assert any(
        "2 seeds, below 3" in r
        for r in receipt["reviews"])


def test_feedback_budget_scored_separately():
    # Budget 3 against k=5: cumulative is by
    # attempt 3 and the delta compares against
    # independent pass@3, with the mismatch named.
    run = ConsistencyRun(
        "budget3",
        _tasks(20, _CLEAN_SEEDS,
               [False, False, True]),
        k=5, feedback_budget=3)
    receipt = audit_run(run)
    pooled = receipt["pooled"]
    assert pooled["cumulative_by_attempt"] == {
        1: 0.0, 2: 0.0, 3: 1.0}
    assert pooled["cumulative_with_feedback"] == 1.0
    assert pooled["feedback_delta_paired"] == 0.0
    assert any(
        "feedback budget 3 differs" in r
        for r in receipt["reviews"])


def test_compare_runs_matched_pool_deltas():
    clean = _arm("clean_consistent")
    flaky = ConsistencyRun(
        "flaky_same_pool", _arm(
            "flaky_high_pass_at_k").tasks, k=5)
    entries = compare_runs([clean, flaky])
    assert entries[0]["pool_match"] is True
    assert entries[0]["deltas"]["pass_at_1"] == 0.0
    assert entries[1]["pool_match"] is True
    assert entries[1]["deltas"]["pass_at_1"] == (
        pytest.approx(0.5 - 0.98))
    assert entries[1]["deltas"]["pass_pow_k"] == (
        pytest.approx(21.0 / 1292.0 - 0.90))
    assert entries[1]["deltas"]["seed_sd"] == 0.0


def test_compare_runs_mismatch_withholds_deltas():
    clean = _arm("clean_consistent")
    other_k = ConsistencyRun(
        "other_k", clean.tasks, k=3,
        feedback_budget=3)
    single = _arm("single_seed")
    small = _arm("small_pool")
    entries = compare_runs(
        [clean, other_k, single, small])
    assert entries[1]["pool_match"] is False
    assert entries[1]["deltas"] is None
    assert any(
        "k differs" in reason
        for reason in entries[1]["pool_mismatches"])
    assert entries[2]["deltas"] is None
    assert any(
        "seed count differs" in reason
        for reason in entries[2]["pool_mismatches"])
    assert entries[3]["deltas"] is None
    assert any(
        "task set differs" in reason
        for reason in entries[3]["pool_mismatches"])


def test_rank_by_consistency_order():
    ranked = rank_by_consistency()
    names = [r["name"] for r in ranked]
    # pass^k 1.0 arms first (seed SD breaks the
    # tie, undefined SD last among them); the
    # flaky arm sits near last despite pass@k
    # 0.9837, above only the pass^k 0.0 arm.
    assert names[0] == "small_pool"
    assert names[1] == "single_seed"
    assert names[2] == "clean_consistent"
    assert names[-1] == "feedback_dependent"
    assert names[-2] == "flaky_high_pass_at_k"
    assert names.index("seed_unstable") > names.index(
        "feedback_hurts")


def test_prior_art_registry_credited():
    sources = [
        entry["source"] for entry in PRIOR_ART_REGISTRY]
    assert "arXiv:2107.03374" in sources
    assert "arXiv:2406.12045" in sources
    assert "arXiv:2612.10884" in sources
    dejavu = [
        entry for entry in PRIOR_ART_REGISTRY
        if entry["source"] == "arXiv:2612.10884"][0]
    assert "secondary-reported" in dejavu["owns"]
    databricks = [
        entry for entry in PRIOR_ART_REGISTRY
        if "Databricks" in entry["name"]][0]
    assert "vendor-reported" in databricks["owns"]
    assert all(
        entry["not_claimed"]
        for entry in PRIOR_ART_REGISTRY)
