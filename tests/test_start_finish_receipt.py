"""Tests for the start finish receipt.

Reference arms are deterministic synthetic stub
arms with round counts, so every rate asserted
here can be checked by hand. They are not
measurements of any model, team, or trial.
"""

import pytest

from trustrun.start_finish_receipt import (
    PRIOR_ART_REGISTRY,
    StartFinishRecord,
    StartFinishRun,
    audit_run,
    compare_runs,
    rank_by_finishes,
    reference_arms,
)


def _arm(name):
    for run in reference_arms():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_run(_arm(name))


def _records(count, arm="agent", **overrides):
    """count identical clean finished records."""
    fields = {
        "started": True,
        "finished": True,
        "abandoned": False,
        "started_at": 0.0,
        "finished_at": 10.0,
        "last_activity_at": 10.0,
        "reopened": False,
    }
    fields.update(overrides)
    return [
        StartFinishRecord(
            "project-%03d" % (i + 1), arm, **fields)
        for i in range(count)]


def test_reference_arm_verdicts():
    verdicts = dict(
        (r.name, audit_run(r)["verdict"])
        for r in reference_arms())
    assert verdicts == {
        "clean_ready": "READY",
        "starts_without_finishes": "BLOCK",
        "abandonment_heavy": "BLOCK",
        "zombie_wip": "BLOCK",
        "arm_ranking_flip": "BLOCK",
        "inflated_headline": "BLOCK",
        "small_pool": "REVIEW",
        "missing_finish_labels": "REVIEW",
    }


def test_clean_ready_exact_numbers():
    receipt = _receipt("clean_ready")
    pooled = receipt["pooled"]
    assert receipt["blocks"] == []
    assert receipt["reviews"] == []
    assert pooled["records"] == 100
    assert pooled["starts"] == 85
    assert pooled["finishes"] == 77
    assert pooled["start_rate"] == pytest.approx(0.85)
    assert pooled["finish_rate"] == pytest.approx(0.77)
    assert pooled["completion_rate"] == (
        pytest.approx(77 / 85.0))
    assert pooled["abandonment_rate"] == (
        pytest.approx(4 / 85.0))
    assert pooled["zombie_share"] == 0.0
    assert pooled["reopen_rate"] == (
        pytest.approx(2 / 77.0))
    assert pooled["time_to_finish_median_days"] == 10.0
    lift = pooled["lifts"]["treated"]
    assert lift["start_lift"] == pytest.approx(0.125)
    assert lift["finish_lift"] == pytest.approx(
        (0.82 - 0.72) / 0.72)
    assert lift["divergence"] < 0
    assert pooled["by_arm"]["control"][
        "completion_rate"] == pytest.approx(0.90)
    assert pooled["by_arm"]["treated"][
        "completion_rate"] == pytest.approx(41 / 45.0)


def test_starts_without_finishes_named_twice():
    receipt = _receipt("starts_without_finishes")
    assert receipt["verdict"] == "BLOCK"
    joined = "\n".join(receipt["blocks"])
    # Measured divergence block, with counts.
    assert "start lift 0.1400" in joined
    assert "57 starts of 100 against 50 of 100" in (
        joined)
    assert "finish lift 0.0250" in joined
    # Interval significance block.
    assert "finish lift interval -0.0640 to " \
        "0.1450 includes zero" in joined
    lift = receipt["pooled"]["lifts"]["treated"]
    assert lift["divergence"] == pytest.approx(0.115)


def test_abandonment_heavy_blocks():
    receipt = _receipt("abandonment_heavy")
    pooled = receipt["pooled"]
    assert pooled["completion_rate"] == (
        pytest.approx(20 / 45.0))
    assert pooled["abandonment_rate"] == (
        pytest.approx(20 / 45.0))
    joined = "\n".join(receipt["blocks"])
    assert "completion rate" in joined
    assert "abandonment rate" in joined


def test_zombie_wip_blocks_on_stale_starts():
    receipt = _receipt("zombie_wip")
    pooled = receipt["pooled"]
    assert pooled["zombies"] == 12
    assert pooled["wip"] == 14
    assert pooled["zombie_share"] == (
        pytest.approx(12 / 45.0))
    assert any(
        "zombie share" in block
        for block in receipt["blocks"])


def test_arm_ranking_flip_named():
    receipt = _receipt("arm_ranking_flip")
    flips = receipt["pooled"]["arm_flips"]
    assert len(flips) == 1
    assert flips[0]["arm_a"] == "arm-a"
    assert flips[0]["start_rate_a"] == (
        pytest.approx(0.96))
    assert flips[0]["finish_rate_a"] == (
        pytest.approx(0.60))
    assert flips[0]["start_rate_b"] == (
        pytest.approx(0.80))
    assert flips[0]["finish_rate_b"] == (
        pytest.approx(0.72))
    assert any(
        "arm ranking flip" in block
        for block in receipt["blocks"])


def test_inflated_headline_conflation_named():
    receipt = _receipt("inflated_headline")
    joined = "\n".join(receipt["blocks"])
    assert "conflation" in joined
    assert "matches start_rate" in joined
    assert "measured finish_rate is 0.6000" in joined


def test_small_pool_coverage_review():
    receipt = _receipt("small_pool")
    assert receipt["verdict"] == "REVIEW"
    assert receipt["blocks"] == []
    assert len(receipt["reviews"]) == 2


def test_missing_finish_labels_review_not_scored():
    receipt = _receipt("missing_finish_labels")
    pooled = receipt["pooled"]
    assert pooled["unlabeled_starts"] == 20
    assert pooled["finish_unlabeled_share"] == 0.5
    # Completion covers labeled starts only:
    # 20 finishes of 20 labeled, not 20 of 40.
    assert pooled["completion_rate"] == 1.0
    assert receipt["verdict"] == "REVIEW"


def test_zero_starts_rates_undefined_not_zero():
    records = [
        StartFinishRecord(
            "project-%03d" % (i + 1), "agent",
            started=False)
        for i in range(30)]
    receipt = audit_run(StartFinishRun(
        "no_starts", records, as_of_day=60.0))
    pooled = receipt["pooled"]
    assert pooled["start_rate"] == 0.0
    assert pooled["finish_rate"] == 0.0
    assert pooled["completion_rate"] is None
    assert pooled["abandonment_rate"] is None
    assert pooled["zombie_share"] is None
    assert pooled["reopen_rate"] is None
    assert receipt["verdict"] == "REVIEW"
    assert any(
        "no starts" in review
        for review in receipt["reviews"])


def test_zero_finishes_completion_zero_measured():
    records = _records(
        30, finished=False, finished_at=None,
        reopened=None, last_activity_at=55.0)
    receipt = audit_run(StartFinishRun(
        "no_finishes", records, as_of_day=60.0))
    pooled = receipt["pooled"]
    assert pooled["completion_rate"] == 0.0
    assert pooled["time_to_finish_count"] == 0
    assert pooled["time_to_finish_median_days"] is None
    assert receipt["verdict"] == "BLOCK"


def test_no_labeled_starts_completion_undefined():
    records = _records(
        30, finished=None, abandoned=None,
        finished_at=None, reopened=None,
        last_activity_at=55.0)
    receipt = audit_run(StartFinishRun(
        "unlabeled", records, as_of_day=60.0))
    pooled = receipt["pooled"]
    assert pooled["completion_rate"] is None
    assert pooled["abandonment_rate"] is None
    assert receipt["verdict"] == "REVIEW"
    assert any(
        "no labeled starts" in review
        for review in receipt["reviews"])


def test_reopen_heavy_blocks():
    records = _records(40)
    for record in records[:12]:
        record.reopened = True
    receipt = audit_run(StartFinishRun(
        "reopen", records, as_of_day=60.0))
    assert receipt["pooled"]["reopen_rate"] == (
        pytest.approx(0.30))
    assert any(
        "reopen rate" in block
        for block in receipt["blocks"])


def test_time_to_finish_summary():
    records = []
    for index, days in enumerate(
            [2.0, 4.0, 6.0, 8.0, 100.0] * 6):
        records.append(StartFinishRecord(
            "project-%03d" % (index + 1), "agent",
            started=True, finished=True,
            abandoned=False, started_at=0.0,
            finished_at=days,
            last_activity_at=days, reopened=False))
    receipt = audit_run(StartFinishRun(
        "durations", records, as_of_day=120.0))
    pooled = receipt["pooled"]
    assert pooled["time_to_finish_count"] == 30
    assert pooled["time_to_finish_median_days"] == 6.0
    assert pooled["time_to_finish_max_days"] == 100.0
    assert pooled["time_to_finish_mean_days"] == (
        pytest.approx(24.0))


def test_zombie_unmeasured_without_timestamps():
    records = _records(
        30, finished=False, finished_at=None,
        started_at=None, last_activity_at=None,
        reopened=None)
    receipt = audit_run(StartFinishRun(
        "no_times", records))
    pooled = receipt["pooled"]
    assert pooled["wip"] == 30
    assert pooled["zombie_share"] is None
    assert any(
        "zombie share is undefined" in review
        for review in receipt["reviews"])


def test_flip_untestable_on_different_projects():
    records = (
        _records(30, arm="arm-a")
        + [StartFinishRecord(
            "other-%03d" % (i + 1), "arm-b",
            started=True, finished=True,
            abandoned=False, started_at=0.0,
            finished_at=10.0,
            last_activity_at=10.0, reopened=False)
           for i in range(30)])
    receipt = audit_run(StartFinishRun(
        "mismatch", records, as_of_day=60.0))
    assert receipt["pooled"]["arm_flips"] == []
    assert len(receipt["pooled"][
        "flip_untestable_pairs"]) == 1
    assert receipt["verdict"] == "REVIEW"


def test_no_flip_within_margin():
    # Start rates differ by one project of 50,
    # inside the flip margin.
    from trustrun.start_finish_receipt import (
        _arm_records)
    records = (
        _arm_records(
            "arm-a", 50, starts=41, finishes=36,
            abandoned=2)
        + _arm_records(
            "arm-b", 50, starts=40, finishes=37,
            abandoned=2))
    receipt = audit_run(StartFinishRun(
        "wobble", records, as_of_day=60.0))
    assert receipt["pooled"]["arm_flips"] == []


def test_divergence_review_band():
    from trustrun.start_finish_receipt import (
        _arm_records)
    # Start lift 0.20, finish lift 0.125:
    # divergence 0.075, in the review band.
    records = (
        _arm_records(
            "control", 100, starts=50,
            finishes=40, abandoned=5)
        + _arm_records(
            "treated", 100, starts=60,
            finishes=45, abandoned=5))
    receipt = audit_run(StartFinishRun(
        "diverging", records, as_of_day=60.0))
    assert receipt["blocks"] == []
    assert any(
        "divergence" in review
        for review in receipt["reviews"])


def test_finish_interval_below_zero_blocks():
    receipt = audit_run(StartFinishRun(
        "falling", _records(40),
        effects={"finish_lift_ci": (-0.30, -0.05)},
        as_of_day=60.0))
    assert any(
        "entirely below zero" in block
        for block in receipt["blocks"])


def test_finishes_without_starts_review():
    receipt = audit_run(StartFinishRun(
        "opposite", _records(40),
        effects={
            "start_lift_ci": (-0.05, 0.08),
            "finish_lift_ci": (0.10, 0.30),
        },
        as_of_day=60.0))
    assert receipt["blocks"] == []
    assert any(
        "finishes without starts" in review
        for review in receipt["reviews"])


def test_effect_points_without_intervals():
    receipt = audit_run(StartFinishRun(
        "points", _records(40),
        effects={
            "start_lift": 0.20,
            "finish_lift": 0.02,
        },
        as_of_day=60.0))
    assert any(
        "supplied effect divergence" in block
        for block in receipt["blocks"])


def test_honest_activity_headline_passes():
    records = _records(40)
    receipt = audit_run(StartFinishRun(
        "honest", records,
        claimed={
            "headline": 1.0,
            "headline_label": "activity",
        },
        as_of_day=60.0))
    assert receipt["verdict"] == "READY"


def test_claimed_lift_overclaim_blocks():
    run = _arm("clean_ready")
    receipt = audit_run(StartFinishRun(
        "lift_claim", run.records,
        claimed={"finish_lift": 0.50},
        as_of_day=60.0))
    assert any(
        "claimed finish_lift" in block
        for block in receipt["blocks"])


def test_claimed_unmeasured_quantity_reviews():
    records = [
        StartFinishRecord(
            "project-%03d" % (i + 1), "agent",
            started=False)
        for i in range(30)]
    receipt = audit_run(StartFinishRun(
        "claim", records,
        claimed={"completion_rate": 0.90},
        as_of_day=60.0))
    assert receipt["blocks"] == []
    assert any(
        "untestable" in review
        for review in receipt["reviews"])


def test_abandonment_claim_understated_blocks():
    receipt = audit_run(StartFinishRun(
        "understate", _arm("abandonment_heavy").records,
        claimed={"abandonment_rate": 0.05},
        as_of_day=60.0))
    assert any(
        "abandonments understated" in block
        for block in receipt["blocks"])


def test_zero_baseline_lift_undefined_review():
    from trustrun.start_finish_receipt import (
        _arm_records)
    records = (
        _arm_records(
            "control", 50, starts=0, finishes=0)
        + _arm_records(
            "treated", 50, starts=40,
            finishes=36, abandoned=2))
    receipt = audit_run(StartFinishRun(
        "zero_base", records, as_of_day=60.0))
    lift = receipt["pooled"]["lifts"]["treated"]
    assert lift["start_lift"] is None
    assert lift["finish_lift"] is None
    assert any(
        "lift for arm treated undefined" in review
        for review in receipt["reviews"])


def test_validation_rejects_bad_inputs():
    with pytest.raises(ValueError):
        StartFinishRecord(
            "p1", "agent", started=False,
            finished=True)
    with pytest.raises(ValueError):
        StartFinishRecord(
            "p1", "agent", started=True,
            finished=True, abandoned=True)
    with pytest.raises(ValueError):
        StartFinishRecord(
            "p1", "agent", started=True,
            finished=False, reopened=True)
    with pytest.raises(ValueError):
        StartFinishRecord(
            "p1", "agent", started=True,
            finished=True, started_at=10.0,
            finished_at=5.0)
    with pytest.raises(ValueError):
        StartFinishRecord("", "agent", started=True)
    with pytest.raises(ValueError):
        StartFinishRun("empty", [])
    with pytest.raises(ValueError):
        StartFinishRun(
            "dup", _records(2) + _records(1))
    with pytest.raises(ValueError):
        StartFinishRun(
            "bad_claim", _records(30),
            claimed={"headline": 0.9})
    with pytest.raises(ValueError):
        StartFinishRun(
            "bad_label", _records(30),
            claimed={
                "headline": 0.9,
                "headline_label": "vibes",
            })
    with pytest.raises(ValueError):
        StartFinishRun(
            "bad_ci", _records(30),
            effects={"finish_lift_ci": (0.2, -0.1)})
    with pytest.raises(ValueError):
        StartFinishRun(
            "bad_baseline", _records(30),
            baseline_arm="nope")
    with pytest.raises(ValueError):
        StartFinishRun(
            "bad_rate", _records(30),
            claimed={"finish_rate": 1.5})


def test_dict_input_accepted():
    receipt = audit_run({
        "name": "dict_run",
        "records": [
            {
                "project_id": "project-%03d" % (i + 1),
                "arm_id": "agent",
                "started": True,
                "finished": True,
                "abandoned": False,
                "started_at": 0.0,
                "finished_at": 5.0,
                "last_activity_at": 5.0,
                "reopened": False,
            }
            for i in range(30)],
        "as_of_day": 60.0,
    })
    assert receipt["verdict"] == "READY"
    assert receipt["pooled"]["finish_rate"] == 1.0


def test_compare_runs_matched_pool_deltas():
    base = _arm("clean_ready")
    worse_records = [
        StartFinishRecord(
            r.project_id, r.arm_id, r.started,
            finished=False if r.finished else r.finished,
            abandoned=r.abandoned,
            started_at=r.started_at,
            finished_at=None,
            last_activity_at=55.0
            if r.started else None,
            reopened=None)
        for r in base.records]
    worse = StartFinishRun(
        "worse", worse_records, as_of_day=60.0)
    entries = compare_runs([base, worse])
    assert entries[0]["pool_match"] is True
    assert entries[0]["deltas"]["finish_rate"] == 0.0
    assert entries[1]["pool_match"] is True
    assert entries[1]["deltas"]["finish_rate"] == (
        pytest.approx(-0.77))


def test_compare_runs_mismatch_withholds_deltas():
    entries = compare_runs(
        [_arm("clean_ready"), _arm("small_pool")])
    assert entries[1]["pool_match"] is False
    assert entries[1]["deltas"] is None
    assert entries[1]["pool_mismatches"]


def test_rank_by_finishes_order():
    ranked = rank_by_finishes()
    names = [r["name"] for r in ranked]
    assert names[0] == "small_pool"
    assert names.index("clean_ready") < names.index(
        "abandonment_heavy")
    assert names[-1] == "abandonment_heavy"


def test_prior_art_registry_credited():
    names = [entry["name"]
             for entry in PRIOR_ART_REGISTRY]
    assert any("Lyttelton" in name for name in names)
    assert any(
        "completion accounting" in name
        for name in names)
    for entry in PRIOR_ART_REGISTRY:
        assert entry["source"]
        assert entry["owns"]
        assert entry["not_claimed"]
