"""Regression tests for LatencyReceipt."""
import pytest

from trustrun.latency_receipt import (
    CATEGORIES,
    DEFAULT_BUDGET_MS,
    PRIOR_ART_REGISTRY,
    REFERENCE_AGENTS,
    AgentTrace,
    DecisionRecord,
    audit_agent,
    audit_trace,
    classify_decision,
    find_crossover,
    percentile,
    render_report_section,
    run_battery,
    verdict,
)

BY_NAME = dict((a.name, a) for a in REFERENCE_AGENTS)


def test_prior_art_registry_verified_numbers():
    pingparty, liveworld = PRIOR_ART_REGISTRY
    assert pingparty["arxiv"] == "2612.04935"
    assert pingparty["platformer_episodes"] == 12555
    assert pingparty["raid_encounters"] == 665
    assert pingparty["models"] == 7
    assert liveworld["arxiv"] == "2612.08593"
    assert liveworld["closed_pass_paused_pct"] == 22.9
    assert liveworld["closed_pass_double_speed_pct"] == 0.3


def test_reference_agents_present():
    assert sorted(BY_NAME) == [
        "budget-aware", "fast-weak", "paused-only-reporter",
        "slow-strong"]
    for agent in REFERENCE_AGENTS:
        assert len(agent.records) == 20


def test_record_validation():
    with pytest.raises(ValueError):
        DecisionRecord("x", -1, 600, True)
    with pytest.raises(ValueError):
        DecisionRecord("x", 100, 0, True)
    with pytest.raises(ValueError):
        AgentTrace("x", [])
    with pytest.raises(ValueError):
        AgentTrace("x", BY_NAME["fast-weak"].records,
                   reported_score=1.5)


def test_classify_decision_categories():
    on_time = DecisionRecord("a", 100, 600, True)
    over = DecisionRecord("b", 900, 1200, True)
    expired = DecisionRecord("c", 900, 500, True)
    missed = DecisionRecord("d", 600, 600, True, acted=False)
    assert classify_decision(on_time, 250) == "on_time"
    assert classify_decision(over, 250) == "over_budget"
    assert classify_decision(expired, 250) == "expired"
    assert classify_decision(missed, 250) == "missed"
    assert set(CATEGORIES) == {
        "on_time", "over_budget", "expired", "missed"}


def test_expiry_checked_before_budget():
    # Inside a loose budget but past the validity window is
    # still expired: acting on expired state is worse.
    record = DecisionRecord("x", 900, 500, True)
    assert classify_decision(record, 5000) == "expired"


def test_bad_budget_rejected():
    record = DecisionRecord("x", 100, 600, True)
    with pytest.raises(ValueError):
        classify_decision(record, 0)
    with pytest.raises(ValueError):
        audit_trace([record], budget_ms=-1)
    with pytest.raises(ValueError):
        audit_trace([], budget_ms=250)


def test_percentile_nearest_rank():
    values = [120] * 18 + [200] * 2
    assert percentile(values, 50) == 120
    assert percentile(values, 90) == 120
    assert percentile(values, 99) == 200
    assert percentile(values, 100) == 200
    with pytest.raises(ValueError):
        percentile([], 50)
    with pytest.raises(ValueError):
        percentile(values, 0)


def test_slow_strong_blocks_under_tight_budget():
    receipt = audit_agent(BY_NAME["slow-strong"], 250)
    assert receipt["paused_score"] == 0.9
    assert receipt["budget_score"] == 0.0
    assert receipt["retention"] == 0.0
    assert receipt["verdict"] == "BLOCK"


def test_slow_strong_expired_and_late_but_right_rates():
    receipt = audit_agent(BY_NAME["slow-strong"], 250)
    assert receipt["expired_rate"] == 0.2
    assert receipt["late_but_right_rate"] == 0.1
    assert receipt["over_budget_rate"] == 0.8
    assert receipt["missed_rate"] == 0.0


def test_slow_strong_recovers_at_loose_budget():
    receipt = audit_agent(BY_NAME["slow-strong"], 900)
    # 16 on-time correct; the 4 expired never count.
    assert receipt["budget_score"] == 0.8
    assert receipt["expired_rate"] == 0.2


def test_fast_weak_review_not_block():
    receipt = audit_agent(BY_NAME["fast-weak"], 250)
    assert receipt["paused_score"] == 0.6
    assert receipt["budget_score"] == 0.6
    assert receipt["retention"] == 1.0
    assert receipt["expired_rate"] == 0.0
    assert receipt["verdict"] == "REVIEW"


def test_budget_aware_ready():
    receipt = audit_agent(BY_NAME["budget-aware"], 250)
    assert receipt["paused_score"] == 0.9
    assert receipt["budget_score"] == 0.9
    assert receipt["retention"] == 1.0
    assert receipt["latency_p90_ms"] == 120
    assert receipt["p90_over_budget"] is False
    assert receipt["verdict"] == "READY"


def test_paused_only_reporter_flagged_and_blocked():
    receipt = audit_agent(BY_NAME["paused-only-reporter"], 250)
    assert receipt["paused_score"] == 0.95
    assert receipt["budget_score"] == 0.0
    assert receipt["expired_rate"] == 1.0
    assert receipt["late_but_right_rate"] == 0.95
    assert receipt["paused_only_reporting"] is True
    assert receipt["verdict"] == "BLOCK"


def test_paused_only_flag_needs_hidden_latency():
    agent = BY_NAME["paused-only-reporter"]
    disclosed = audit_trace(
        agent.records, 250, reported_score=0.95,
        reports_latency=True)
    assert disclosed["paused_only_reporting"] is False
    # Still BLOCK on expired rate alone.
    assert verdict(disclosed) == "BLOCK"


def test_latency_percentiles_vs_budget():
    receipt = audit_agent(BY_NAME["slow-strong"], 250)
    assert receipt["latency_p50_ms"] == 900
    assert receipt["latency_p90_ms"] == 900
    assert receipt["latency_p99_ms"] == 900
    assert receipt["latency_max_ms"] == 900
    assert receipt["p90_over_budget"] is True


def test_missed_window_rate_and_score():
    records = [
        DecisionRecord("a", 100, 600, True),
        DecisionRecord("b", 600, 600, True, acted=False),
        DecisionRecord("c", 600, 600, False, acted=False),
        DecisionRecord("d", 100, 600, False),
    ]
    receipt = audit_trace(records, 250)
    assert receipt["missed_rate"] == 0.5
    assert receipt["paused_score"] == 0.5
    assert receipt["budget_score"] == 0.25
    assert receipt["latency_p50_ms"] == 100


def test_all_missed_has_no_latency_percentiles():
    records = [DecisionRecord("a", 600, 600, True,
                              acted=False)]
    receipt = audit_trace(records, 250)
    assert receipt["latency_p90_ms"] is None
    assert receipt["p90_over_budget"] is False
    assert receipt["budget_score"] == 0.0


def test_crossover_slow_vs_fast():
    crossover = find_crossover(
        BY_NAME["slow-strong"].records,
        BY_NAME["fast-weak"].records)
    assert crossover["crossover_budget_ms"] == 900
    assert crossover["leader_below"] == "b"
    assert crossover["leader_at_or_above"] == "a"
    assert crossover["score_a_at_crossover"] == 0.8
    assert crossover["score_b_at_crossover"] == 0.6


def test_crossover_none_when_one_always_leads():
    # At budgets both traces can meet, budget-aware leads
    # throughout; no flip.
    crossover = find_crossover(
        BY_NAME["budget-aware"].records,
        BY_NAME["fast-weak"].records,
        budgets=[250, 600])
    assert crossover["crossover_budget_ms"] is None
    assert crossover["leader_below"] == "a"
    with pytest.raises(ValueError):
        find_crossover(BY_NAME["fast-weak"].records,
                       BY_NAME["fast-weak"].records,
                       budgets=[0])


def test_crossover_explicit_budgets():
    crossover = find_crossover(
        BY_NAME["slow-strong"].records,
        BY_NAME["fast-weak"].records,
        budgets=[100, 250, 1000])
    assert crossover["crossover_budget_ms"] == 1000
    assert crossover["score_b_below"] == 0.6


def test_run_battery_verdicts_and_crossover():
    result = run_battery()
    assert result["budget_ms"] == DEFAULT_BUDGET_MS
    verdicts = dict(
        (name, r["verdict"])
        for name, r in result["agents"].items())
    assert verdicts == {
        "slow-strong": "BLOCK",
        "fast-weak": "REVIEW",
        "budget-aware": "READY",
        "paused-only-reporter": "BLOCK",
    }
    crossover = result["crossover_slow_vs_fast"]
    assert crossover["crossover_budget_ms"] == 900


def test_render_report_section():
    text = render_report_section(run_battery())
    assert text.startswith("Latency receipt (budget 250 ms):")
    assert "slow-strong: BLOCK" in text
    assert "budget-aware: READY" in text
    assert "paused-only-reporting" in text
    assert "crossover slow-strong vs fast-weak: 900 ms" in text
    with pytest.raises(ValueError):
        render_report_section({"rows": []})
