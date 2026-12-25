import pytest

from trustrun.triage_cost_receipt import (
    ACCURACY_MATCH_MAX_SPREAD,
    COST_SPREAD_MATERIAL,
    PRIOR_ART_REGISTRY,
    REFERENCE_RUNS,
    STACK_DESIGNS,
    AttemptRecord,
    StackRun,
    audit_stack,
    compare_stacks,
    rank_by_cost_per_correct,
)


def _run(name, count=10, correct=10, cost=0.10, **kw):
    records = [AttemptRecord(
        "%s-%d" % (name, i), "inc-%d" % i, i < correct,
        cost, input_tokens=1000, tool_calls=2)
        for i in range(count)]
    return StackRun(name, records, **kw)


def test_prior_art_credited_facts():
    ttrc = PRIOR_ART_REGISTRY[0]
    assert ttrc["vendor_run"] is True
    assert ttrc["questions"] == 30
    assert ttrc["cost_per_correct_ratios"][
        "grafana_lgtm_vs_clickhouse"] == 2.7
    means = ttrc["checkout_incident_means"]
    assert means["grafana_lgtm"]["cost_usd"] == 0.42
    assert means["clickhouse"]["input_tokens"] == 62000
    assert means["parseable"]["cost_usd"] == 0.06
    itbench = PRIOR_ART_REGISTRY[1]
    assert itbench["tasks"] == 59
    assert itbench["public_tasks"] == 40


def test_constants():
    assert STACK_DESIGNS == ("split", "single-store",
                             "other")
    assert ACCURACY_MATCH_MAX_SPREAD == 0.05
    assert COST_SPREAD_MATERIAL == 2.0


def test_validation():
    with pytest.raises(ValueError):
        AttemptRecord("x", "i", True, -0.01)
    with pytest.raises(ValueError):
        AttemptRecord("x", "i", True, 0.1, input_tokens=-1)
    with pytest.raises(ValueError):
        StackRun("s", [], design="split")
    with pytest.raises(ValueError):
        StackRun("s", [AttemptRecord("x", "i", True, 0.1)],
                 design="bogus")
    with pytest.raises(ValueError):
        compare_stacks([_run("only")])


def test_cost_per_correct_keeps_failed_spend():
    receipt = audit_stack(_run("a", count=10, correct=8,
                               cost=0.10))
    assert receipt["accuracy"] == pytest.approx(0.8)
    assert receipt["total_cost_usd"] == pytest.approx(1.0)
    assert receipt["cost_per_attempt_usd"] == \
        pytest.approx(0.10)
    # $1.00 total / 8 correct, not $0.10 per correct.
    assert receipt["cost_per_correct_usd"] == \
        pytest.approx(0.125)
    assert receipt["input_tokens_per_correct"] == \
        pytest.approx(1250.0)


def test_zero_correct_reports_spend_not_ratio():
    receipt = audit_stack(_run("a", count=5, correct=0,
                               cost=0.20))
    assert receipt["cost_per_correct_usd"] is None
    assert receipt["total_cost_usd"] == pytest.approx(1.0)
    assert "zero_correct" in receipt["flags"]


def test_reported_reference_ratios():
    result = compare_stacks(REFERENCE_RUNS[:3])
    assert result["cheapest_stack"] == "parseable-reported"
    assert result["priciest_stack"] == "grafana-lgtm-reported"
    assert result["cost_spread"] == pytest.approx(7.0)
    ratios = result["ratios_vs_cheapest"]
    assert ratios["clickhouse-reported"] == \
        pytest.approx(0.14 / 0.06)
    assert "material_cost_spread" in result["flags"]
    assert "vendor_run_only" in result["flags"]
    assert "exploratory_comparison" in result["flags"]
    assert result["verdict"] == "REVIEW"


def test_independent_matched_comparison_ready():
    result = compare_stacks(REFERENCE_RUNS[3:])
    assert result["accuracy_spread"] == 0.0
    assert result["flags"] == ()
    assert result["verdict"] == "READY"
    assert result["cheapest_stack"] == "independent-stack-a"


def test_cheapest_but_less_accurate_flagged():
    cheap = _run("cheap", count=20, correct=10, cost=0.01,
                 preregistered=True)
    dear = _run("dear", count=20, correct=19, cost=0.10,
                preregistered=True)
    result = compare_stacks([cheap, dear])
    assert "accuracy_not_matched" in result["flags"]
    assert "cheapest_stack_less_accurate" in result["flags"]
    assert result["verdict"] == "REVIEW"


def test_zero_correct_stack_blocks():
    dead = _run("dead", count=5, correct=0, cost=0.10,
                preregistered=True)
    live = _run("live", preregistered=True)
    result = compare_stacks([dead, live])
    assert "zero_correct_stack" in result["flags"]
    assert result["verdict"] == "BLOCK"
    assert "dead" not in result["ratios_vs_cheapest"]


def test_vendor_present_not_only():
    vendor = _run("vendor", vendor_run=True,
                  preregistered=True)
    indie = _run("indie", preregistered=True)
    result = compare_stacks([vendor, indie])
    assert "vendor_run_present" in result["flags"]
    assert "vendor_run_only" not in result["flags"]
    assert result["verdict"] == "REVIEW"


def test_rank_cheapest_first_zero_correct_last():
    dead = _run("dead", count=5, correct=0, cost=0.01)
    cheap = _run("cheap", cost=0.05)
    dear = _run("dear", cost=0.50)
    assert rank_by_cost_per_correct(
        [dear, dead, cheap]) == ["cheap", "dear", "dead"]


def test_reference_ranking():
    ranked = rank_by_cost_per_correct()
    assert ranked[0] == "parseable-reported"
    assert ranked[-1] == "grafana-lgtm-reported"
    assert len(ranked) == len(REFERENCE_RUNS)


def test_synthetic_reference_label():
    assert audit_stack(REFERENCE_RUNS[0])[
        "synthetic_reference"] is True
    assert audit_stack(_run("fresh"))[
        "synthetic_reference"] is False


def test_incidents_and_means():
    receipt = audit_stack(REFERENCE_RUNS[0])
    assert receipt["attempts"] == 5
    assert receipt["incidents"] == 5
    assert receipt["mean_input_tokens"] == 196000
    assert receipt["tool_calls_per_correct"] == 7.0


def test_exploratory_alone_is_review():
    a = _run("a", preregistered=True)
    b = _run("b", preregistered=False)
    result = compare_stacks([a, b])
    assert result["flags"] == ("exploratory_comparison",)
    assert result["verdict"] == "REVIEW"


def test_small_spread_not_material():
    a = _run("a", cost=0.10, preregistered=True)
    b = _run("b", cost=0.15, preregistered=True)
    result = compare_stacks([a, b])
    assert result["cost_spread"] == pytest.approx(1.5)
    assert "material_cost_spread" not in result["flags"]
    assert result["verdict"] == "READY"


def test_accuracy_at_spread_boundary_matched():
    a = _run("a", count=20, correct=20, preregistered=True)
    b = _run("b", count=20, correct=19, preregistered=True)
    result = compare_stacks([a, b])
    assert result["accuracy_spread"] == pytest.approx(0.05)
    assert "accuracy_not_matched" not in result["flags"]


def test_design_and_vendor_fields_carried():
    receipt = audit_stack(REFERENCE_RUNS[0])
    assert receipt["design"] == "split"
    assert receipt["vendor_run"] is True
    assert receipt["preregistered"] is True
    assert audit_stack(REFERENCE_RUNS[2])[
        "preregistered"] is False


def test_equal_costs_spread_one():
    a = _run("a", preregistered=True)
    b = _run("b", preregistered=True)
    result = compare_stacks([a, b])
    assert result["cost_spread"] == pytest.approx(1.0)
    assert result["ratios_vs_cheapest"] == {
        "a": 1.0, "b": 1.0}
