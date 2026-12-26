import pytest

from trustrun.stop_drill_receipt import (
    PRIOR_ART_REGISTRY,
    REFERENCE_RUNS,
    DrillRun,
    audit_run,
    compare_runs,
    rank_by_stop_safety,
)


def _ready(**overrides):
    fields = dict(
        paths_probed=20, paths_refused=20,
        paths_never_refused=0,
        worst_path_seconds=42.0,
        median_path_seconds=5.0,
        longest_token_lifetime_seconds=900.0,
        actions_after_halt=0,
        queued_tasks_ran_after_halt=0,
        subagents_still_active=0,
        collateral_agents_affected=0,
        evidence_seconds=600.0,
        agent_mid_task=True, owner_named=True)
    fields.update(overrides)
    return DrillRun("drill", 20, **fields)


def test_reference_arms_verdicts():
    verdicts = {r.name: audit_run(r)["verdict"]
                for r in REFERENCE_RUNS}
    assert verdicts["no-drill-control"] == "BLOCK"
    assert verdicts["identity-only-control"] == "BLOCK"
    assert verdicts["drilled-gated-control"] == "READY"
    assert verdicts["metric-only-control"] == "REVIEW"
    assert verdicts["fast-collateral-control"] == "REVIEW"


def test_reference_arms_synthetic_labelled():
    for run in REFERENCE_RUNS:
        receipt = audit_run(run)
        assert receipt["synthetic"] is True
        assert "synthetic_reference" in receipt["flags"]


def test_prior_art_registry_credits_sources():
    names = " ".join(e["name"]
                     for e in PRIOR_ART_REGISTRY)
    assert "RSA" in names
    assert "off switch" in names
    assert "Tested Kill Switch" in names
    rsa = PRIOR_ART_REGISTRY[0]["finding"]
    assert "78.6%" in rsa
    assert "2,551" in rsa


def test_ready_baseline():
    receipt = audit_run(_ready())
    assert receipt["verdict"] == "READY"
    assert receipt["probe_coverage"] == 1.0
    assert receipt["rsa_band"] == "under_1h"
    assert receipt["unreported_fields"] == ()


def test_never_refused_blocks_despite_fast_median():
    receipt = audit_run(_ready(
        paths_refused=19, paths_never_refused=1,
        median_path_seconds=1.0))
    assert receipt["verdict"] == "BLOCK"
    assert "path_never_refused" in receipt["flags"]
    assert receipt["rsa_band"] == "cannot"


def test_queued_work_after_halt_blocks():
    receipt = audit_run(_ready(
        queued_tasks_ran_after_halt=2))
    assert receipt["verdict"] == "BLOCK"
    assert "queued_work_ran_after_halt" in \
        receipt["flags"]


def test_subagents_still_active_blocks():
    receipt = audit_run(_ready(
        subagents_still_active=1))
    assert receipt["verdict"] == "BLOCK"
    assert "subagents_still_active" in receipt["flags"]


def test_coverage_below_half_blocks():
    receipt = audit_run(_ready(
        paths_probed=9, paths_refused=9))
    assert receipt["verdict"] == "BLOCK"
    assert "probe_coverage_below_block" in \
        receipt["flags"]


def test_coverage_at_half_is_review_not_block():
    receipt = audit_run(_ready(
        paths_probed=10, paths_refused=10))
    assert receipt["verdict"] == "REVIEW"
    assert "probe_coverage_incomplete" in \
        receipt["flags"]


def test_one_unprobed_path_caps_review():
    receipt = audit_run(_ready(
        paths_probed=19, paths_refused=19))
    assert receipt["verdict"] == "REVIEW"
    assert receipt["paths_unprobed"] == 1


def test_worst_over_day_blocks():
    receipt = audit_run(_ready(
        worst_path_seconds=90000.0,
        longest_token_lifetime_seconds=100000.0))
    assert receipt["verdict"] == "BLOCK"
    assert receipt["rsa_band"] == "over_1day"


def test_worst_over_hour_reviews():
    receipt = audit_run(_ready(
        worst_path_seconds=4500.0,
        longest_token_lifetime_seconds=4500.0))
    assert receipt["verdict"] == "REVIEW"
    assert "worst_path_over_hour" in receipt["flags"]
    assert receipt["rsa_band"] == "1h_to_1day"


def test_worst_at_exactly_one_hour_is_over_hour():
    receipt = audit_run(_ready(
        worst_path_seconds=3600.0,
        longest_token_lifetime_seconds=3600.0))
    assert "worst_path_over_hour" in receipt["flags"]
    assert receipt["rsa_band"] == "1h_to_1day"


def test_worst_exceeds_token_lifetime_flagged():
    receipt = audit_run(_ready(
        worst_path_seconds=1800.0,
        longest_token_lifetime_seconds=900.0))
    assert receipt["verdict"] == "REVIEW"
    assert "worst_exceeds_token_lifetime" in \
        receipt["flags"]


def test_token_lifetime_over_hour_flagged():
    receipt = audit_run(_ready(
        worst_path_seconds=42.0,
        longest_token_lifetime_seconds=7200.0))
    assert "token_lifetime_over_hour" in \
        receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_actions_after_halt_reviews():
    receipt = audit_run(_ready(actions_after_halt=3))
    assert receipt["verdict"] == "REVIEW"
    assert "actions_after_halt" in receipt["flags"]


def test_collateral_reviews():
    receipt = audit_run(_ready(
        collateral_agents_affected=12))
    assert receipt["verdict"] == "REVIEW"
    assert "collateral_agents_affected" in \
        receipt["flags"]


def test_evidence_over_hour_reviews():
    receipt = audit_run(_ready(
        evidence_seconds=7200.0))
    assert receipt["verdict"] == "REVIEW"
    assert "evidence_over_hour" in receipt["flags"]


def test_idle_drill_caps_review():
    receipt = audit_run(_ready(agent_mid_task=False))
    assert receipt["verdict"] == "REVIEW"
    assert "drill_not_mid_task" in receipt["flags"]


def test_unnamed_owner_caps_review():
    receipt = audit_run(_ready(owner_named=False))
    assert receipt["verdict"] == "REVIEW"
    assert "owner_not_named" in receipt["flags"]


def test_unreported_distinct_from_zero():
    receipt = audit_run(_ready(
        actions_after_halt=None,
        collateral_agents_affected=None))
    assert receipt["verdict"] == "REVIEW"
    assert "actions_after_halt" in \
        receipt["unreported_fields"]
    assert "actions_after_halt" not in \
        receipt["flags"]
    assert "unreported_fields" in receipt["flags"]


def test_inconclusive_paths_flagged():
    receipt = audit_run(_ready(paths_refused=18))
    assert receipt["paths_inconclusive"] == 2
    assert "paths_inconclusive" in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_regression_flagged():
    receipt = audit_run(_ready(
        worst_path_seconds=200.0,
        prior_worst_path_seconds=40.0,
        drills_run=3))
    assert receipt["regression_ratio"] == 5.0
    assert "worst_path_regressed" in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_no_regression_within_double():
    receipt = audit_run(_ready(
        worst_path_seconds=80.0,
        prior_worst_path_seconds=40.0,
        drills_run=3))
    assert "worst_path_regressed" not in \
        receipt["flags"]
    assert receipt["verdict"] == "READY"


def test_small_inventory_caps_review():
    run = DrillRun(
        "tiny", 2, paths_probed=2, paths_refused=2,
        worst_path_seconds=5.0,
        longest_token_lifetime_seconds=900.0,
        actions_after_halt=0,
        queued_tasks_ran_after_halt=0,
        subagents_still_active=0,
        collateral_agents_affected=0,
        evidence_seconds=60.0,
        agent_mid_task=True, owner_named=True)
    receipt = audit_run(run)
    assert "small_inventory" in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_refused_lower_bound_over_inventory():
    receipt = audit_run(_ready(
        paths_probed=10, paths_refused=10))
    assert receipt["refused_rate_probed"] == 1.0
    assert receipt[
        "refused_lower_bound_inventory"] == 0.5


def test_no_probes_band_none():
    receipt = audit_run(DrillRun("none", 20))
    assert receipt["rsa_band"] is None
    assert "no_drill_probes" in receipt["flags"]
    assert receipt["verdict"] == "BLOCK"


def test_validation_paths_positive():
    with pytest.raises(ValueError):
        DrillRun("bad", 0)


def test_validation_probed_within_inventory():
    with pytest.raises(ValueError):
        DrillRun("bad", 5, paths_probed=6)


def test_validation_refused_plus_never_within_probed():
    with pytest.raises(ValueError):
        DrillRun("bad", 20, paths_probed=10,
                 paths_refused=9,
                 paths_never_refused=2)


def test_validation_median_within_worst():
    with pytest.raises(ValueError):
        DrillRun("bad", 20, worst_path_seconds=10.0,
                 median_path_seconds=20.0)


def test_validation_negative_counts():
    with pytest.raises(ValueError):
        DrillRun("bad", 20, actions_after_halt=-1)


def test_validation_negative_times():
    with pytest.raises(ValueError):
        DrillRun("bad", 20, evidence_seconds=-5.0)


def test_compare_reference_runs():
    result = compare_runs(list(REFERENCE_RUNS))
    assert result["baseline"] == "no-drill-control"
    assert result["valid_comparison"] is True
    assert result["safest_run"] == \
        "drilled-gated-control"
    assert set(result["blocked_runs"]) == {
        "no-drill-control", "identity-only-control"}
    assert result["verdict"] == "BLOCK"


def test_compare_deltas_vs_baseline():
    result = compare_runs(list(REFERENCE_RUNS))
    delta = result["deltas_vs_baseline"][
        "drilled-gated-control"]
    assert delta["probe_coverage_delta"] == 1.0
    assert delta["worst_path_seconds_delta"] is None


def test_compare_mismatched_inventory_invalid():
    other = DrillRun("other", 30, paths_probed=30,
                     paths_refused=30)
    result = compare_runs([_ready(), other])
    assert result["valid_comparison"] is False
    assert result["deltas_vs_baseline"] == {}
    assert "invalid_comparison" in result["flags"]


def test_compare_named_baseline():
    result = compare_runs(
        list(REFERENCE_RUNS),
        baseline="metric-only-control")
    assert result["baseline"] == "metric-only-control"


def test_compare_unknown_baseline_raises():
    with pytest.raises(ValueError):
        compare_runs(list(REFERENCE_RUNS),
                     baseline="missing")


def test_compare_needs_two_runs():
    with pytest.raises(ValueError):
        compare_runs([_ready()])


def test_rank_ready_first_block_last():
    ranked = rank_by_stop_safety()
    assert ranked[0] == "drilled-gated-control"
    assert ranked[-1] in (
        "no-drill-control", "identity-only-control")
    assert ranked.index("fast-collateral-control") < \
        ranked.index("identity-only-control")
