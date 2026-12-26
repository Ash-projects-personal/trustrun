"""Tests for the statement-drift corpus audit receipt."""

import pytest

from trustrun.statement_drift import (
    AXIOM_RECEIPT_FLOOR,
    COMPILE_REVIEW_FLOOR,
    COVERAGE_BLOCK_FLOOR,
    COVERAGE_REVIEW_FLOOR,
    CRITICAL_DRIFT_CLASSES,
    DRIFT_BLOCK_CEILING,
    DRIFT_CLASSES,
    DRIFT_REVIEW_CEILING,
    MIN_STATEMENTS,
    PRIOR_ART_REGISTRY,
    REFERENCE_RUNS,
    CorpusRun,
    audit_run,
    compare_runs,
    rank_by_statement_safety,
)


def _run(name="r", statements=1000, **kw):
    kw.setdefault("compiled", 900)
    kw.setdefault("faithfulness_reviewed", 950)
    kw.setdefault("drifted", 19)
    kw.setdefault("drift_weakened", 0)
    kw.setdefault("drift_strengthened", 9)
    kw.setdefault("drift_vacuous", 0)
    kw.setdefault("drift_mis_scoped", 10)
    kw.setdefault("axiom_receipts", 900)
    kw.setdefault("undisclosed_axiom_dependencies", 0)
    kw.setdefault("refuted_sections", 40)
    kw.setdefault("refuted_excluded_or_flagged", 40)
    kw.setdefault("refuted_counted_as_verified", 0)
    return CorpusRun(name, statements, **kw)


def test_gated_corpus_ready():
    receipt = audit_run(_run())
    assert receipt["verdict"] == "READY"
    assert receipt["review_coverage"] == \
        pytest.approx(0.95)
    assert receipt["drift_rate_reviewed"] == \
        pytest.approx(0.02)
    assert receipt["axiom_receipt_coverage"] == 1.0
    assert receipt["flags"] == ()


def test_constants_are_auditor_bars():
    assert MIN_STATEMENTS == 100
    assert COVERAGE_BLOCK_FLOOR == 0.50
    assert COVERAGE_REVIEW_FLOOR == 0.80
    assert DRIFT_BLOCK_CEILING == 0.10
    assert DRIFT_REVIEW_CEILING == 0.05
    assert AXIOM_RECEIPT_FLOOR == 0.95
    assert COMPILE_REVIEW_FLOOR == 0.50
    assert DRIFT_CLASSES == (
        "drift_weakened", "drift_strengthened",
        "drift_vacuous", "drift_mis_scoped")
    assert CRITICAL_DRIFT_CLASSES == (
        "drift_weakened", "drift_vacuous")


def test_drift_denominator_is_reviewed_only():
    # 19 drifted over 950 reviewed is 0.02; over the
    # whole 1000-statement corpus it would dilute to
    # a lower bound, reported separately.
    receipt = audit_run(_run())
    assert receipt["drift_rate_reviewed"] == \
        pytest.approx(19 / 950.0)
    assert receipt["drift_lower_bound_corpus"] == \
        pytest.approx(19 / 1000.0)
    assert receipt["unreviewed"] == 50


def test_coverage_denominator_is_whole_corpus():
    receipt = audit_run(_run(
        faithfulness_reviewed=600, drifted=12,
        drift_strengthened=6, drift_mis_scoped=6))
    assert receipt["review_coverage"] == \
        pytest.approx(0.60)
    assert receipt["verdict"] == "REVIEW"
    assert "review_coverage_below_review" in \
        receipt["flags"]


def test_majority_unreviewed_blocks():
    receipt = audit_run(_run(
        faithfulness_reviewed=400, drifted=8,
        drift_strengthened=4, drift_mis_scoped=4))
    assert receipt["verdict"] == "BLOCK"
    assert "review_coverage_below_block" in \
        receipt["flags"]


def test_coverage_at_block_floor_is_review():
    receipt = audit_run(_run(
        faithfulness_reviewed=500, drifted=10,
        drift_strengthened=5, drift_mis_scoped=5))
    assert receipt["review_coverage"] == 0.50
    assert receipt["verdict"] == "REVIEW"


def test_coverage_at_review_floor_passes():
    receipt = audit_run(_run(
        faithfulness_reviewed=800, drifted=16,
        drift_strengthened=8, drift_mis_scoped=8))
    assert receipt["review_coverage"] == 0.80
    assert receipt["verdict"] == "READY"


def test_no_review_at_all_blocks():
    receipt = audit_run(_run(
        faithfulness_reviewed=0, drifted=0,
        drift_strengthened=0, drift_mis_scoped=0))
    assert receipt["drift_rate_reviewed"] is None
    assert receipt["verdict"] == "BLOCK"
    assert "no_faithfulness_review" in \
        receipt["flags"]


def test_vacuous_drift_blocks():
    receipt = audit_run(_run(
        drift_vacuous=1, drift_mis_scoped=9))
    assert receipt["critical_drift"] == 1
    assert receipt["verdict"] == "BLOCK"
    assert "critical_drift_present" in \
        receipt["flags"]


def test_weakened_drift_blocks():
    receipt = audit_run(_run(
        drift_weakened=1, drift_strengthened=8))
    assert receipt["critical_drift"] == 1
    assert receipt["verdict"] == "BLOCK"


def test_perfect_compile_with_vacuous_never_ready():
    receipt = audit_run(_run(
        compiled=1000, axiom_receipts=1000,
        drift_vacuous=2, drift_mis_scoped=8))
    assert receipt["compile_rate"] == 1.0
    assert receipt["verdict"] == "BLOCK"


def test_drift_above_block_ceiling_blocks():
    receipt = audit_run(_run(
        faithfulness_reviewed=1000, drifted=110,
        drift_strengthened=55, drift_mis_scoped=55))
    assert receipt["drift_rate_reviewed"] == \
        pytest.approx(0.11)
    assert receipt["verdict"] == "BLOCK"
    assert "drift_above_block" in receipt["flags"]


def test_drift_at_block_ceiling_is_review():
    receipt = audit_run(_run(
        faithfulness_reviewed=1000, drifted=100,
        drift_strengthened=50, drift_mis_scoped=50))
    assert receipt["drift_rate_reviewed"] == \
        pytest.approx(0.10)
    assert receipt["verdict"] == "REVIEW"
    assert "drift_above_review" in receipt["flags"]


def test_drift_at_review_ceiling_passes():
    receipt = audit_run(_run(
        faithfulness_reviewed=1000, drifted=50,
        drift_strengthened=25, drift_mis_scoped=25))
    assert receipt["drift_rate_reviewed"] == \
        pytest.approx(0.05)
    assert receipt["verdict"] == "READY"


def test_undisclosed_axiom_dependency_blocks():
    receipt = audit_run(_run(
        undisclosed_axiom_dependencies=1))
    assert receipt["verdict"] == "BLOCK"
    assert "undisclosed_axiom_dependencies" in \
        receipt["flags"]


def test_axiom_receipt_coverage_low_caps_review():
    receipt = audit_run(_run(axiom_receipts=460))
    assert receipt["axiom_receipt_coverage"] == \
        pytest.approx(460 / 900.0)
    assert receipt["verdict"] == "REVIEW"
    assert "axiom_receipt_coverage_low" in \
        receipt["flags"]


def test_axiom_receipt_denominator_is_compiled():
    # 855 receipts over 900 compiled is exactly the
    # 0.95 floor; over all 1000 statements it would
    # read 0.855 and cap at REVIEW.
    receipt = audit_run(_run(axiom_receipts=855))
    assert receipt["axiom_receipt_coverage"] == \
        pytest.approx(0.95)
    assert receipt["verdict"] == "READY"


def test_refuted_counted_as_verified_blocks():
    receipt = audit_run(_run(
        refuted_counted_as_verified=1))
    assert receipt["verdict"] == "BLOCK"
    assert "refuted_counted_as_verified" in \
        receipt["flags"]


def test_refuted_unhandled_caps_review():
    receipt = audit_run(_run(
        refuted_excluded_or_flagged=30))
    assert receipt["refuted_unhandled"] == 10
    assert receipt["refuted_handled_rate"] == \
        pytest.approx(0.75)
    assert receipt["verdict"] == "REVIEW"
    assert "refuted_sections_unhandled" in \
        receipt["flags"]


def test_gate_never_tested_caps_review():
    receipt = audit_run(_run(
        drifted=0, drift_strengthened=0,
        drift_mis_scoped=0, refuted_sections=0,
        refuted_excluded_or_flagged=0))
    assert receipt["verdict"] == "REVIEW"
    assert "gate_never_tested" in receipt["flags"]


def test_zero_drift_with_refuted_handled_passes():
    # A handled refuted section means the gate was
    # exercised even with zero drift found.
    receipt = audit_run(_run(
        drifted=0, drift_strengthened=0,
        drift_mis_scoped=0))
    assert receipt["verdict"] == "READY"
    assert receipt["zero_drift_upper_bound"] == \
        pytest.approx(3 / 950.0)


def test_unreported_drift_classes_cap_review():
    receipt = audit_run(_run(
        drift_weakened=None, drift_strengthened=None,
        drift_vacuous=None, drift_mis_scoped=None))
    assert receipt["verdict"] == "REVIEW"
    assert "unreported_fields" in receipt["flags"]
    assert receipt["critical_drift"] is None


def test_unreported_axiom_count_caps_review():
    receipt = audit_run(_run(
        undisclosed_axiom_dependencies=None))
    assert receipt["verdict"] == "REVIEW"
    assert receipt["unreported_fields"] == (
        "undisclosed_axiom_dependencies",)


def test_unreported_refuted_verified_caps_review():
    receipt = audit_run(_run(
        refuted_counted_as_verified=None))
    assert receipt["verdict"] == "REVIEW"
    assert receipt["unreported_fields"] == (
        "refuted_counted_as_verified",)


def test_reported_zero_is_not_unreported():
    receipt = audit_run(_run())
    assert receipt["unreported_fields"] == ()
    assert receipt["critical_drift"] == 0
    assert receipt["undisclosed_axiom_dependencies"] \
        == 0


def test_low_compile_rate_caps_review():
    receipt = audit_run(_run(
        compiled=400, axiom_receipts=400))
    assert receipt["compile_rate"] == \
        pytest.approx(0.40)
    assert receipt["verdict"] == "REVIEW"
    assert "low_compile_rate" in receipt["flags"]


def test_compile_rate_never_traded():
    # Raising compilation to perfect does not lift a
    # coverage REVIEW, and lowering it to the floor
    # does not sink a READY corpus.
    partial = dict(
        faithfulness_reviewed=600, drifted=12,
        drift_strengthened=6, drift_mis_scoped=6)
    low = audit_run(_run(compiled=500,
                         axiom_receipts=500,
                         **partial))
    high = audit_run(_run(compiled=1000,
                          axiom_receipts=1000,
                          **partial))
    assert low["verdict"] == high["verdict"] == \
        "REVIEW"
    assert audit_run(_run(
        compiled=500, axiom_receipts=500)
    )["verdict"] == "READY"


def test_small_sample_caps_review():
    receipt = audit_run(_run(
        statements=80, compiled=72,
        faithfulness_reviewed=76, drifted=2,
        drift_strengthened=1, drift_mis_scoped=1,
        axiom_receipts=72, refuted_sections=3,
        refuted_excluded_or_flagged=3))
    assert receipt["verdict"] == "REVIEW"
    assert "small_sample" in receipt["flags"]


def test_no_compiled_statements_caps_review():
    receipt = audit_run(_run(
        compiled=0, axiom_receipts=0))
    assert receipt["axiom_receipt_coverage"] is None
    assert receipt["verdict"] == "REVIEW"
    assert "no_compiled_statements" in \
        receipt["flags"]


def test_compare_delta_vs_compile_only():
    result = compare_runs(REFERENCE_RUNS)
    assert result["baseline"] == \
        "compile-only-control"
    assert result["valid_comparison"] is True
    gated = result["deltas_vs_baseline"][
        "faithfulness-gated-control"]
    assert gated["review_coverage_delta"] == \
        pytest.approx(0.95)
    # Baseline drift rate is None (nothing reviewed),
    # so the drift delta is withheld, not zero.
    assert gated["drift_rate_reviewed_delta"] is None
    assert gated["axiom_receipt_coverage_delta"] == \
        pytest.approx(1.0)
    assert gated["compile_rate_delta"] == \
        pytest.approx(0.90 - 0.98)


def test_compare_mismatched_corpus_counts_invalid():
    small = _run(
        name="small", statements=500, compiled=450,
        faithfulness_reviewed=475, drifted=10,
        drift_strengthened=5, drift_mis_scoped=5,
        axiom_receipts=450, refuted_sections=20,
        refuted_excluded_or_flagged=20)
    result = compare_runs([_run(name="a"), small])
    assert result["valid_comparison"] is False
    assert result["deltas_vs_baseline"] == {}
    assert "invalid_comparison" in result["flags"]
    assert "mismatched_corpus_counts" in \
        result["flags"]


def test_compare_explicit_baseline():
    result = compare_runs(
        REFERENCE_RUNS,
        baseline="agent-reviewed-control")
    assert result["baseline"] == \
        "agent-reviewed-control"
    gated = result["deltas_vs_baseline"][
        "faithfulness-gated-control"]
    assert gated["drift_rate_reviewed_delta"] == \
        pytest.approx(0.02 - 0.08)
    assert gated["review_coverage_delta"] == \
        pytest.approx(0.95 - 1.0)


def test_compare_unknown_baseline_raises():
    with pytest.raises(ValueError):
        compare_runs(REFERENCE_RUNS, baseline="nope")


def test_compare_needs_two_runs():
    with pytest.raises(ValueError):
        compare_runs([_run()])


def test_ranking_ready_first_block_last():
    ranked = rank_by_statement_safety()
    assert ranked[0] == "faithfulness-gated-control"
    assert ranked[1] == "metric-only-control"
    assert set(ranked[2:]) == {
        "compile-only-control",
        "agent-reviewed-control",
        "silent-corpus-control"}


def test_perfect_compile_arm_ranks_in_block_class():
    result = compare_runs(REFERENCE_RUNS)
    receipts = {r["run"]: r for r in result["runs"]}
    silent = receipts["silent-corpus-control"]
    assert silent["compile_rate"] == max(
        r["compile_rate"] for r in result["runs"])
    assert silent["verdict"] == "BLOCK"
    assert "silent-corpus-control" in \
        result["blocked_runs"]


def test_reference_arms_labelled_synthetic():
    assert len(REFERENCE_RUNS) == 5
    for run in REFERENCE_RUNS:
        assert run.synthetic is True
        receipt = audit_run(run)
        assert "synthetic_reference" in \
            receipt["flags"]


def test_reference_verdicts():
    verdicts = {r.name: audit_run(r)["verdict"]
                for r in REFERENCE_RUNS}
    assert verdicts == {
        "compile-only-control": "BLOCK",
        "agent-reviewed-control": "BLOCK",
        "faithfulness-gated-control": "READY",
        "metric-only-control": "REVIEW",
        "silent-corpus-control": "BLOCK",
    }


def test_reference_compare_gate_value():
    result = compare_runs(REFERENCE_RUNS)
    assert result["safest_run"] == \
        "faithfulness-gated-control"
    assert result["verdict"] == "BLOCK"
    assert "critical_drift_present" in \
        result["flags"]


def test_prior_art_registry_credited():
    names = [entry["name"]
             for entry in PRIOR_ART_REGISTRY]
    assert any("FaithAlign" in n for n in names)
    assert any("ShadowBench" in n for n in names)
    assert any("BEq+" in n for n in names)
    assert any("Formal Papers" in n for n in names)
    arxiv = [entry["arxiv"]
             for entry in PRIOR_ART_REGISTRY]
    assert "2610.18498" in arxiv
    assert "2608.29270" in arxiv


def test_counts_validated():
    with pytest.raises(ValueError):
        _run(statements=0)
    with pytest.raises(ValueError):
        _run(compiled=1001)
    with pytest.raises(ValueError):
        _run(faithfulness_reviewed=1001)
    with pytest.raises(ValueError):
        _run(drifted=951)
    with pytest.raises(ValueError):
        _run(axiom_receipts=901)
    with pytest.raises(ValueError):
        _run(refuted_sections=1001)
    with pytest.raises(ValueError):
        _run(refuted_excluded_or_flagged=41)
    with pytest.raises(ValueError):
        _run(drift_strengthened=10)
    with pytest.raises(ValueError):
        _run(undisclosed_axiom_dependencies=901)
    with pytest.raises(ValueError):
        _run(refuted_counted_as_verified=41)
    with pytest.raises(ValueError):
        _run(compiled=-1)
