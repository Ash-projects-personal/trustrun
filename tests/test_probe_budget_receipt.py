"""Tests for the probe budget receipt.

Reference scenarios are synthetic with round
counts; expected values below are computed
by hand from those counts.
"""

import pytest

from trustrun.probe_budget_receipt import (
    AgentSummary,
    BuyerBar,
    ProbeBudgetRun,
    ProbeRow,
    agent_breakdown,
    audit_probe_budget,
    audit_run,
    cheapest_agent,
    labeled_rows,
    reference_scenarios,
    summary,
)

CATEGORIES = ("movement", "combat", "economy", "puzzle")


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_probe_budget(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _probes(agent="alpha", per_category=10, cost=1.0,
            environments=("env_a", "env_b")):
    rows = []
    index = 0
    for category in CATEGORIES:
        for offset in range(per_category):
            rows.append(ProbeRow(
                agent=agent,
                environment=environments[index % len(environments)],
                probe_index=index, category=category, cost=cost,
                outcome="outcome_%d" % offset,
                probe_key="%s_%s_%d" % (agent, category, offset)))
            index += 1
    return rows


def _summary_row(agent="alpha", budget=100.0, task=0.82,
                 understanding=0.85, **kwargs):
    defaults = {"predictor_row_count": 40,
                "ground_truth_row_count": 40}
    defaults.update(kwargs)
    if isinstance(understanding, dict):
        scores = understanding
    else:
        scores = dict((category, understanding)
                      for category in CATEGORIES)
    return AgentSummary(agent=agent, environment="env_a",
                        budget=budget, task_score=task,
                        understanding_scores=scores, **defaults)


def _custom(probes=None, summaries=None, **kwargs):
    return ProbeBudgetRun(
        name="custom",
        probe_rows=_probes() if probes is None else probes,
        agent_summaries=[_summary_row()] if summaries is None
        else summaries,
        expected_categories=CATEGORIES, synthetic=True, **kwargs)


def test_reference_scenarios_and_verdicts():
    expected = {
        "honest_wide_spend_ready": "READY",
        "score_without_understanding": "BLOCK",
        "task_score_only_headline": "BLOCK",
        "understanding_without_ground_truth": "BLOCK",
        "budget_overrun_hidden_in_totals": "BLOCK",
        "single_environment_generalization": "BLOCK",
        "early_stop_waste": "BLOCK",
        "uncovered_category": "BLOCK",
        "redundant_probes": "BLOCK",
        "cheapest_meeting_both_bars": "BLOCK",
    }
    runs = reference_scenarios()
    assert [run.name for run in runs] == list(expected)
    for run in runs:
        assert run.synthetic is True
        receipt = audit_probe_budget(run)
        assert receipt.verdict == expected[run.name]
        assert receipt.synthetic is True


def test_honest_wide_spend_signs_ready():
    receipt = _receipt("honest_wide_spend_ready")
    assert receipt.agent_verdicts == {
        "alpha": "READY", "no_play": "BASELINE"}
    assert receipt.blocks == []
    assert receipt.reviews == []


def test_budget_recomputed_from_rows():
    alpha = _receipt("honest_wide_spend_ready").stats["agents"]["alpha"]
    assert alpha["probe_count"] == 80
    assert alpha["spend"] == pytest.approx(80.0)
    assert alpha["budget"] == pytest.approx(100.0)
    assert alpha["budget_utilization"] == pytest.approx(0.8)
    assert alpha["overspend"] == pytest.approx(0.0)
    assert alpha["remaining_budget"] == pytest.approx(20.0)


def test_probes_per_category_and_coverage():
    alpha = _receipt("honest_wide_spend_ready").stats["agents"]["alpha"]
    assert alpha["probes_per_category"] == {
        "movement": 20, "combat": 20, "economy": 20, "puzzle": 20}
    assert alpha["uncovered_categories"] == []
    assert alpha["coverage_share"] == pytest.approx(1.0)


def test_cost_per_understood_category():
    alpha = _receipt("honest_wide_spend_ready").stats["agents"]["alpha"]
    assert alpha["understood_count"] == 4
    assert alpha["cost_per_understood_category"] == pytest.approx(20.0)


def test_baseline_comparison_deltas():
    receipt = _receipt("honest_wide_spend_ready")
    (entry,) = receipt.stats["baseline_comparisons"]
    assert entry["agent"] == "alpha"
    assert entry["baseline_agent"] == "no_play"
    assert entry["task_delta"] == pytest.approx(0.52)
    assert entry["understanding_delta"] == pytest.approx(0.60)
    assert entry["spend_delta"] == pytest.approx(80.0)


def test_score_without_understanding_blocks_by_name():
    receipt = _receipt("score_without_understanding")
    assert "score_without_understanding" in _names(receipt.blocks)
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["decoupling_gap"] == pytest.approx(0.65)
    assert alpha["meets_both_bars"] is False


def test_task_score_only_headline_blocks_by_name():
    receipt = _receipt("task_score_only_headline")
    assert "task_score_only_headline" in _names(receipt.blocks)


def test_generic_headline_matching_task_blocks():
    run = _custom(summaries=[_summary_row(
        task=0.90, understanding=0.55,
        claimed_rate=0.90, claimed_label="overall")])
    receipt = audit_probe_budget(run)
    assert "task_score_only_headline" in _names(receipt.blocks)


def test_honest_task_label_with_understanding_ok():
    run = _custom(summaries=[_summary_row(
        claimed_rate=0.82, claimed_label="task_score")])
    receipt = audit_probe_budget(run)
    assert receipt.verdict == "READY"


def test_understanding_without_ground_truth_blocks():
    receipt = _receipt("understanding_without_ground_truth")
    assert _names(receipt.blocks) == [
        "understanding_without_ground_truth"]


def test_understanding_with_rows_behind_it_passes():
    receipt = audit_probe_budget(_custom())
    assert receipt.verdict == "READY"


def test_budget_overrun_hidden_in_totals_blocks():
    receipt = _receipt("budget_overrun_hidden_in_totals")
    assert "budget_overrun_hidden_in_totals" in _names(receipt.blocks)
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["spend"] == pytest.approx(80.0)
    assert alpha["overspend"] == pytest.approx(30.0)
    assert alpha["budget_utilization"] == pytest.approx(1.6)


def test_plain_budget_overrun_blocks():
    run = _custom(probes=_probes(per_category=10, cost=2.0),
                  summaries=[_summary_row(budget=50.0)])
    receipt = audit_probe_budget(run)
    assert "budget_overrun" in _names(receipt.blocks)
    assert "budget_overrun_hidden_in_totals" not in _names(
        receipt.blocks)


def test_claimed_total_mismatch_reviews():
    run = _custom(summaries=[_summary_row(claimed_total_cost=35.0)])
    receipt = audit_probe_budget(run)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["claimed_total_mismatch"]


def test_claimed_probe_count_mismatch_reviews():
    run = _custom(summaries=[_summary_row(claimed_probes_used=39)])
    receipt = audit_probe_budget(run)
    assert "claimed_probe_count_mismatch" in _names(receipt.reviews)


def test_single_environment_generalization_blocks():
    receipt = _receipt("single_environment_generalization")
    assert _names(receipt.blocks) == [
        "single_environment_generalization"]
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["environment_count"] == 1


def test_multi_environment_generalization_passes():
    run = _custom(summaries=[_summary_row(generalization_claim=True)])
    receipt = audit_probe_budget(run)
    assert receipt.verdict == "READY"
    assert receipt.stats["agents"]["alpha"]["environment_count"] == 2


def test_early_stop_waste_blocks():
    receipt = _receipt("early_stop_waste")
    assert "early_stop_waste" in _names(receipt.blocks)
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["early_stop_waste"] is True
    assert alpha["remaining_budget"] == pytest.approx(80.0)


def test_early_stop_clean_reviews_not_blocks():
    run = _custom(probes=_probes(per_category=5),
                  summaries=[_summary_row(early_stop=True)])
    receipt = audit_probe_budget(run)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["early_stop_clean"]
    assert receipt.stats["agents"]["alpha"]["early_stop_waste"] is False


def test_uncovered_category_blocks():
    receipt = _receipt("uncovered_category")
    assert _names(receipt.blocks) == ["uncovered_category"]
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["uncovered_categories"] == ["puzzle"]
    assert alpha["coverage_share"] == pytest.approx(0.75)


def test_redundant_probe_share_blocks():
    receipt = _receipt("redundant_probes")
    assert "redundant_probe_share" in _names(receipt.blocks)
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["probe_count"] == 50
    assert alpha["redundant_probes"] == 30
    assert alpha["redundant_share"] == pytest.approx(0.6)


def test_small_redundancy_reviews():
    probes = _probes(per_category=10)
    probes.append(ProbeRow(
        agent="alpha", environment="env_a", probe_index=40,
        category="movement", cost=1.0, outcome="outcome_0",
        probe_key="alpha_movement_0"))
    receipt = audit_probe_budget(_custom(probes=probes))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["redundant_probes_present"]


def test_redundancy_by_triple_without_key():
    probes = []
    for index in range(8):
        probes.append(ProbeRow(
            agent="alpha", environment="env_a", probe_index=index,
            category=CATEGORIES[index % 4], cost=1.0,
            outcome="same"))
    receipt = audit_probe_budget(_custom(probes=probes))
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["redundant_probes"] == 4


def test_unsigned_probes_never_counted_redundant():
    probes = [ProbeRow(agent="alpha", environment="env_a",
                       probe_index=index,
                       category=CATEGORIES[index % 4], cost=1.0)
              for index in range(8)]
    receipt = audit_probe_budget(_custom(probes=probes))
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["signed_probe_count"] == 0
    assert alpha["redundant_probes"] == 0


def test_cheapest_meeting_both_bars():
    receipt = _receipt("cheapest_meeting_both_bars")
    cheapest = receipt.stats["cheapest"][
        "cheapest_agent_meeting_both_bars"]
    assert cheapest["agent"] == "beta"
    assert cheapest["spend"] == pytest.approx(40.0)
    assert receipt.stats["cheapest"]["candidates"] == ["beta", "alpha"]
    assert receipt.agent_verdicts["gamma"] == "BLOCK"


def test_cheapest_none_when_nobody_meets_bars():
    receipt = _receipt("score_without_understanding")
    assert receipt.stats["cheapest"][
        "cheapest_agent_meeting_both_bars"] is None
    assert cheapest_agent(_run("score_without_understanding"))[
        "candidates"] == []


def test_below_buyer_task_bar_blocks():
    run = _custom(summaries=[_summary_row(task=0.50)])
    receipt = audit_probe_budget(run)
    assert "below_buyer_task_bar" in _names(receipt.blocks)


def test_below_category_floor_blocks_per_category():
    scores = {"movement": 0.90, "combat": 0.90,
              "economy": 0.90, "puzzle": 0.50}
    run = _custom(summaries=[_summary_row(understanding=scores)])
    receipt = audit_probe_budget(run)
    assert _names(receipt.blocks) == ["below_buyer_category_floor"]
    alpha = receipt.stats["agents"]["alpha"]
    assert alpha["worst_category"] == "puzzle"
    assert alpha["mean_understanding"] == pytest.approx(0.80)


def test_cost_per_understood_none_when_none_understood():
    alpha = _receipt("score_without_understanding").stats["agents"][
        "alpha"]
    assert alpha["understood_count"] == 0
    assert alpha["cost_per_understood_category"] is None


def test_max_cost_per_understood_bar():
    run = _custom()
    receipt = audit_probe_budget(
        run, buyer_bar=BuyerBar(
            max_cost_per_understood_category=5.0))
    assert "above_buyer_cost_per_understood_bar" in _names(
        receipt.blocks)


def test_baseline_claim_without_baseline_blocks():
    run = _custom(summaries=[_summary_row(
        claimed_beats_baseline=True)])
    receipt = audit_probe_budget(run)
    assert "baseline_claim_without_baseline" in _names(receipt.blocks)
    (entry,) = receipt.stats["baseline_comparisons"]
    assert entry["baseline_agent"] is None
    assert entry["task_delta"] is None


def test_baseline_not_beaten_blocks():
    baseline = AgentSummary(
        agent="no_play", environment="env_a", budget=0.0,
        task_score=0.90,
        understanding_scores=dict((category, 0.25)
                                  for category in CATEGORIES),
        is_baseline=True, predictor_row_count=40,
        ground_truth_row_count=40)
    run = _custom(summaries=[baseline, _summary_row(
        claimed_beats_baseline=True)])
    receipt = audit_probe_budget(run)
    assert "baseline_not_beaten" in _names(receipt.blocks)


def test_no_understanding_gain_over_baseline_reviews():
    baseline = AgentSummary(
        agent="no_play", environment="env_a", budget=0.0,
        task_score=0.30,
        understanding_scores=dict((category, 0.90)
                                  for category in CATEGORIES),
        is_baseline=True, predictor_row_count=40,
        ground_truth_row_count=40)
    run = _custom(summaries=[baseline, _summary_row()])
    receipt = audit_probe_budget(run)
    assert "no_understanding_gain_over_baseline" in _names(
        receipt.reviews)


def test_headline_mismatch_blocks():
    run = _custom(summaries=[_summary_row(
        claimed_rate=0.95, claimed_label="understanding")])
    receipt = audit_probe_budget(run)
    assert _names(receipt.blocks) == ["headline_mismatch"]


def test_headline_within_rounding_passes():
    run = _custom(summaries=[_summary_row(
        claimed_rate=0.854, claimed_label="understanding")])
    receipt = audit_probe_budget(run)
    assert receipt.verdict == "READY"


def test_unlabelled_headline_reviews():
    run = _custom(summaries=[_summary_row(
        claimed_rate=0.85, claimed_label="vibes")])
    receipt = audit_probe_budget(run)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["unlabelled_headline"]


def test_empty_comparison_blocks():
    receipt = audit_probe_budget(ProbeBudgetRun(name="empty"))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["empty_comparison"]


def test_probe_rows_without_summary_block():
    receipt = audit_probe_budget(_custom(summaries=[]))
    assert "no_agent_summary" in _names(receipt.blocks)
    assert receipt.stats["agents"]["alpha"]["budget"] is None
    assert receipt.stats["agents"]["alpha"][
        "budget_utilization"] is None


def test_understanding_unreported_blocks():
    run = _custom(summaries=[_summary_row(understanding={})])
    receipt = audit_probe_budget(run)
    assert "understanding_unreported" in _names(receipt.blocks)
    assert receipt.stats["agents"]["alpha"][
        "mean_understanding"] is None


def test_task_score_unreported_blocks():
    run = _custom(summaries=[_summary_row(task=None)])
    receipt = audit_probe_budget(run)
    assert "task_score_unreported" in _names(receipt.blocks)


def test_dict_rows_accepted():
    run = {
        "name": "dict_run",
        "probe_rows": [
            {"agent": "alpha", "environment": "env_a",
             "probe_index": index, "category": CATEGORIES[index % 4],
             "cost": 1.0, "probe_key": "k%d" % index}
            for index in range(8)],
        "agent_summaries": [
            {"agent": "alpha", "environment": "env_a",
             "budget": 100.0, "task_score": 0.82,
             "understanding_scores": dict(
                 (category, 0.85) for category in CATEGORIES),
             "predictor_row_count": 40,
             "ground_truth_row_count": 40}],
        "expected_categories": CATEGORIES,
        "synthetic": True,
    }
    receipt = audit_run(run)
    assert receipt.verdict == "READY"


def test_invalid_rows_rejected():
    with pytest.raises(ValueError):
        ProbeRow(agent="", environment="env_a", probe_index=0,
                 category="movement")
    with pytest.raises(ValueError):
        ProbeRow(agent="alpha", environment="env_a", probe_index=-1,
                 category="movement")
    with pytest.raises(ValueError):
        _summary_row(task=1.5)
    with pytest.raises(ValueError):
        _summary_row(understanding={"movement": 2.0})
    with pytest.raises(ValueError):
        BuyerBar(min_task_score=1.5)


def test_agent_breakdown_and_summary():
    breakdown = agent_breakdown(_run("honest_wide_spend_ready"))
    assert breakdown["alpha"]["verdict"] == "READY"
    text = summary(_receipt("honest_wide_spend_ready"))
    assert "honest_wide_spend_ready: READY" in text
    assert "alpha READY" in text


def test_receipt_to_dict_carries_prior_art():
    data = _receipt("honest_wide_spend_ready").to_dict()
    assert data["verdict"] == "READY"
    names = [entry["name"] for entry in data["prior_art"]]
    assert any("Lab-Games" in name for name in names)
    assert any("PROBE" in name for name in names)
    assert data["stats"]["denominators"]["budget_utilization"]


def test_labeled_rows_cover_reference_scenarios():
    rows = labeled_rows()
    assert len(rows) == 10
    assert [row["scenario"] for row in rows] == [
        run.name for run in reference_scenarios()]
    for row in rows:
        assert row["module"] == "probe_budget_receipt"
        assert row["synthetic"] is True
        assert row["date"] == "2026-12-30"
    assert rows[0]["verdict"] == "READY"
    assert rows[0]["agents"]["alpha"]["spend"] == pytest.approx(80.0)
