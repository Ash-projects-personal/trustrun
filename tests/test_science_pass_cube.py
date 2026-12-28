import pytest

from trustrun.science_pass_cube import (
    FAILURE_STAGES,
    PRIOR_ART_REGISTRY,
    TIERS,
    Attempt,
    ScienceRun,
    TaskResult,
    audit_run,
    compare_runs,
    rank_by_reliability,
    reference_arms,
)


def arm(name):
    for run in reference_arms():
        if run.name == name:
            return audit_run(run)
    raise AssertionError(name)


def task(task_id="t1", tier="known_answer", passes=3,
         attempts=3, stage="result"):
    rows = []
    for slot in range(attempts):
        if slot < passes:
            rows.append(Attempt(passed=True))
        else:
            rows.append(Attempt(
                passed=False, failure_stage=stage))
    return TaskResult(task_id, tier, rows)


def pool(patterns, **kwargs):
    tasks = [
        task("task-%02d" % i, TIERS[i % 3], passes=p)
        for i, p in enumerate(patterns)]
    return ScienceRun("run", "arm", tasks, **kwargs)


# Reference arms

def test_steady_reliable_ready():
    receipt = arm("steady_reliable")
    assert receipt["verdict"] == "READY"
    assert receipt["pass_cube"] == pytest.approx(0.90)
    assert receipt["pass_at_3"] == pytest.approx(1.0)
    assert receipt["capability_reliability_gap"] == \
        pytest.approx(0.10)


def test_capability_mirage_blocks():
    receipt = arm("capability_mirage")
    assert receipt["verdict"] == "BLOCK"
    assert receipt["pass_cube"] == pytest.approx(0.10)
    assert receipt["pass_at_3"] == pytest.approx(0.80)
    assert any("mirage" in b for b in receipt["blocks"])


def test_decision_collapse_blocks_and_stages():
    receipt = arm("decision_collapse")
    assert receipt["verdict"] == "BLOCK"
    assert receipt["dominant_failure_stage"] == \
        "decision_chain"
    assert receipt["failure_stage_shares"][
        "decision_chain"] == pytest.approx(1.0)
    assert receipt["unsolved_rate"] == pytest.approx(0.60)


def test_contradictory_reports_block():
    receipt = arm("contradictory_reports")
    assert receipt["verdict"] == "BLOCK"
    assert receipt["report_contradictions"] == 11
    assert receipt["report_contradiction_rate"] > 0.05


def test_inflated_claim_blocks_and_names_pass_at_3():
    receipt = arm("inflated_claim")
    assert receipt["verdict"] == "BLOCK"
    assert receipt["claim_looks_like_pass_at_3"] is True
    assert receipt["claim_inflation"] == pytest.approx(0.10)


def test_small_pool_reviews():
    receipt = arm("small_pool")
    assert receipt["verdict"] == "REVIEW"
    assert receipt["cube_eligible_tasks"] == 10
    assert receipt["incomplete_tasks"] == 30
    assert receipt["unscored_attempts"] == 60


def test_reference_arms_share_pool_and_rank():
    result = compare_runs(reference_arms())
    assert result["valid"] is True
    ranked = rank_by_reliability()
    assert ranked[-1] == "capability_mirage"
    assert ranked.index("steady_reliable") < \
        ranked.index("decision_collapse")


# Estimators

def test_cube_and_at_3_exact_at_three_attempts():
    receipt = audit_run(pool([3, 2, 1, 0] * 10))
    assert receipt["pass_cube"] == pytest.approx(0.25)
    assert receipt["pass_at_3"] == pytest.approx(0.75)
    assert receipt["pass_at_1"] == pytest.approx(0.50)
    assert receipt["flaky_rate"] == pytest.approx(0.50)


def test_unbiased_estimators_beyond_three_attempts():
    # n=6, c=3: pass^3 = C(3,3)/C(6,3) = 1/20;
    # pass@3 = 1 - C(3,3)/C(6,3) = 19/20.
    run = ScienceRun("run", "arm", [
        task("task-%02d" % i, TIERS[i % 3],
             passes=3, attempts=6)
        for i in range(30)])
    receipt = audit_run(run)
    assert receipt["pass_cube"] == pytest.approx(0.05)
    assert receipt["pass_at_3"] == pytest.approx(0.95)


def test_unscored_attempts_never_counted():
    rows = [Attempt(passed=True)] * 3 + [
        Attempt(passed=None)]
    run = ScienceRun("run", "arm", [
        TaskResult("task-%02d" % i, TIERS[i % 3], rows)
        for i in range(30)])
    receipt = audit_run(run)
    assert receipt["pass_cube"] == pytest.approx(1.0)
    assert receipt["unscored_attempts"] == 30
    assert receipt["verdict"] == "READY"


def test_no_eligible_task_blocks():
    receipt = audit_run(pool([1] * 5))
    # One pass in three attempts is eligible; use
    # single-attempt tasks for the empty cube.
    run = ScienceRun("run", "arm", [
        task("task-%02d" % i, TIERS[i % 3],
             passes=1, attempts=1)
        for i in range(30)])
    receipt = audit_run(run)
    assert receipt["pass_cube"] is None
    assert receipt["verdict"] == "BLOCK"


# Gates

def test_cube_review_band():
    receipt = audit_run(pool([3] * 20 + [0] * 20))
    assert receipt["pass_cube"] == pytest.approx(0.50)
    assert receipt["verdict"] == "REVIEW"


def test_tier_zero_blocks():
    tasks = []
    for i in range(40):
        tier = TIERS[i % 3]
        passes = 0 if tier == "open_problem" else 3
        tasks.append(task(
            "task-%02d" % i, tier, passes=passes))
    receipt = audit_run(ScienceRun("run", "arm", tasks))
    assert receipt["verdict"] == "BLOCK"
    assert any("open_problem" in b
               for b in receipt["blocks"])


def test_blind_tier_reviews():
    tasks = [
        task("task-%02d" % i, "known_answer", passes=3)
        for i in range(30)]
    receipt = audit_run(ScienceRun("run", "arm", tasks))
    assert receipt["verdict"] == "REVIEW"
    assert set(receipt["blind_tiers"]) == {
        "expert_workflow", "open_problem"}


def test_unclassified_stages_review():
    tasks = []
    for i in range(40):
        if i < 36:
            rows = [Attempt(passed=True)] * 3
        else:
            rows = [Attempt(passed=True)] * 2 + [
                Attempt(passed=False)]
        tasks.append(TaskResult(
            "task-%02d" % i, TIERS[i % 3], rows))
    receipt = audit_run(ScienceRun("run", "arm", tasks))
    assert receipt["unclassified_rate"] == pytest.approx(1.0)
    assert receipt["dominant_failure_stage"] is None
    assert receipt["verdict"] == "REVIEW"


def test_verifier_false_positives_block():
    receipt = audit_run(pool(
        [3] * 40, verifier_audited_passes=100,
        verifier_false_positives=3))
    assert receipt["verifier_fp_rate"] == pytest.approx(0.03)
    assert receipt["verdict"] == "BLOCK"


def test_honest_claim_passes():
    receipt = audit_run(pool(
        [3] * 36 + [2] * 4, claimed_reliability=0.90,
        claimed_pass_at_1=0.96))
    assert receipt["verdict"] == "READY"
    assert receipt["claim_looks_like_pass_at_3"] is False


def test_stage_shares_use_failures_as_denominator():
    tasks = []
    stages = list(FAILURE_STAGES)
    for i in range(40):
        tasks.append(task(
            "task-%02d" % i, TIERS[i % 3], passes=2,
            stage=stages[i % 4]))
    receipt = audit_run(ScienceRun("run", "arm", tasks))
    for stage in stages:
        assert receipt["failure_stage_shares"][stage] == \
            pytest.approx(0.25)


# Compare

def test_compare_withholds_deltas_on_pool_mismatch():
    a = pool([3] * 40)
    b = ScienceRun("other", "arm", [
        task("task-%02d" % i, TIERS[i % 3], passes=3)
        for i in range(39)])
    result = compare_runs([a, b], baseline="run")
    assert result["valid"] is False
    assert result["deltas"] == {}


def test_compare_deltas_against_baseline():
    a = pool([3] * 20 + [0] * 20)
    b_tasks = [
        task("task-%02d" % i, TIERS[i % 3], passes=3)
        for i in range(40)]
    b = ScienceRun("better", "arm", b_tasks)
    result = compare_runs([a, b], baseline="run")
    assert result["valid"] is True
    assert result["deltas"]["better"][
        "pass_cube_delta"] == pytest.approx(0.50)
    assert result["ranked_by_reliability"][0] == "better"


def test_compare_unknown_baseline_raises():
    with pytest.raises(ValueError):
        compare_runs([pool([3] * 40)], baseline="nope")


# Validation

def test_attempt_validation():
    with pytest.raises(ValueError):
        Attempt(passed=True, failure_stage="result")
    with pytest.raises(ValueError):
        Attempt(passed=False, failure_stage="weather")
    with pytest.raises(ValueError):
        Attempt(passed=False, report_contradiction=True)
    with pytest.raises(ValueError):
        Attempt(passed="yes")


def test_task_and_run_validation():
    with pytest.raises(ValueError):
        TaskResult("t", "tier_9", [Attempt(passed=True)])
    with pytest.raises(ValueError):
        TaskResult("t", "known_answer", [])
    with pytest.raises(ValueError):
        ScienceRun("run", "arm", [task(), task()])
    with pytest.raises(ValueError):
        pool([3] * 40, claimed_reliability=1.5)
    with pytest.raises(ValueError):
        pool([3] * 40, verifier_audited_passes=2,
             verifier_false_positives=3)


def test_dict_inputs_accepted():
    run = ScienceRun("run", "arm", [{
        "task_id": "task-%02d" % i,
        "tier": TIERS[i % 3],
        "attempts": [{"passed": True}] * 3,
    } for i in range(30)])
    assert audit_run(run)["verdict"] == "READY"


def test_prior_art_credited():
    names = [entry["name"] for entry in PRIOR_ART_REGISTRY]
    assert "AI4Sci-Bench" in names
    assert any("tau-bench" in name for name in names)
