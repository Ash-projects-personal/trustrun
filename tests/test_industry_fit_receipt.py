"""Tests for the industry-fit receipt.

Reference arms are deterministic synthetic stub
arms with round counts, so every rate asserted
here can be checked by hand. They are not survey
results and not measurements of any vendor.
"""

import pytest

from trustrun.industry_fit_receipt import (
    AXES,
    GENERIC,
    PRIOR_ART_REGISTRY,
    FitCase,
    VendorRun,
    audit_run,
    compare_runs,
    rank_by_worst_axis,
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
        "industry_native": "READY",
        "generic_mirage": "BLOCK",
        "perturbation_fragile": "BLOCK",
        "audit_blind": "BLOCK",
        "inflated_claim": "BLOCK",
        "small_pool": "REVIEW",
    }


def test_industry_native_axis_rates():
    receipt = _receipt("industry_native")
    assert receipt["generic_pass_rate"] == pytest.approx(0.90)
    by_axis = receipt["by_axis"]
    assert by_axis["regulation"]["base_pass_rate"] == (
        pytest.approx(0.90))
    assert by_axis["workflow"]["base_pass_rate"] == (
        pytest.approx(0.85))
    assert by_axis["decision_logic"]["base_pass_rate"] == (
        pytest.approx(0.90))
    assert receipt["worst_axis"] == "workflow"
    assert receipt["worst_axis_pass_rate"] == (
        pytest.approx(0.85))
    assert receipt["audit_coverage"] == pytest.approx(1.0)
    assert receipt["retrofit_risk"] is False
    assert receipt["blind_axes"] == ()
    assert receipt["unperturbed_axes"] == ()


def test_no_blended_fit_score():
    receipt = _receipt("generic_mirage")
    assert "fit_score" not in receipt
    assert "overall_pass_rate" not in receipt
    assert set(receipt["by_axis"]) == set(AXES)


def test_generic_mirage_is_retrofit_risk():
    receipt = _receipt("generic_mirage")
    assert receipt["generic_pass_rate"] == pytest.approx(0.95)
    assert receipt["worst_axis"] == "regulation"
    assert receipt["worst_axis_pass_rate"] == (
        pytest.approx(0.40))
    assert receipt["generic_gap"] == pytest.approx(0.55)
    assert receipt["retrofit_risk"] is True
    assert any("retrofit risk" in b
               for b in receipt["blocks"])


def test_perturbation_fragile_degradation():
    receipt = _receipt("perturbation_fragile")
    by_axis = receipt["by_axis"]
    assert by_axis["regulation"]["degradation"] == (
        pytest.approx(0.50))
    assert by_axis["workflow"]["degradation"] == (
        pytest.approx(0.40))
    assert receipt["worst_degradation_axis"] == "regulation"
    assert receipt["worst_degradation"] == (
        pytest.approx(0.50))
    assert any("degradation" in b
               for b in receipt["blocks"])


def test_perturbation_kinds_reported_per_axis():
    receipt = _receipt("industry_native")
    kinds = receipt["by_axis"]["regulation"][
        "by_perturbation"]
    assert "regulation_variant" in kinds
    assert "terminology_swap" in kinds
    total = sum(k["cases"] for k in kinds.values())
    assert total == 10


def test_audit_blind_coverage_blocks():
    receipt = _receipt("audit_blind")
    assert receipt["audit_coverage"] == pytest.approx(0.50)
    assert receipt["evidence_checked_cases"] == 90
    assert receipt["evidence_complete_cases"] == 45
    assert any("coverage" in b for b in receipt["blocks"])


def test_inflated_claim_matches_generic_pool():
    receipt = _receipt("inflated_claim")
    assert receipt["claimed_fit"] == pytest.approx(0.95)
    assert receipt["worst_axis_pass_rate"] == (
        pytest.approx(0.75))
    assert receipt["claim_inflation"] == pytest.approx(0.20)
    assert receipt["claim_looks_like_generic"] is True
    assert any("inflates" in b for b in receipt["blocks"])


def test_small_pool_reviews_on_case_count():
    receipt = _receipt("small_pool")
    assert receipt["industry_base_scored_cases"] == 18
    assert receipt["worst_axis_pass_rate"] == (
        pytest.approx(1.0))
    assert receipt["verdict"] == "REVIEW"
    assert any("below" in r for r in receipt["reviews"])


def test_blind_and_unperturbed_axes():
    cases = [
        FitCase("g1", GENERIC, passed=True,
                evidence_complete=True),
        FitCase("r1", "regulation", passed=True,
                evidence_complete=True),
    ]
    receipt = audit_run(VendorRun(
        "partial", "partial", "banking", cases))
    assert receipt["blind_axes"] == (
        "workflow", "decision_logic")
    assert receipt["unperturbed_axes"] == ("regulation",)
    assert receipt["by_axis"]["workflow"][
        "base_pass_rate"] is None
    assert receipt["by_axis"]["regulation"][
        "degradation"] is None


def test_no_industry_cases_blocks():
    cases = [
        FitCase("g%d" % i, GENERIC, passed=True,
                evidence_complete=True)
        for i in range(5)
    ]
    receipt = audit_run(VendorRun(
        "generic_only", "generic_only", "banking",
        cases))
    assert receipt["verdict"] == "BLOCK"
    assert receipt["worst_axis"] is None
    assert receipt["audit_coverage"] is None


def test_unscored_cases_reported_not_counted():
    cases = [
        FitCase("r1", "regulation", passed=True,
                evidence_complete=True),
        FitCase("r2", "regulation", passed=None,
                evidence_complete=None),
        FitCase("r3", "regulation", passed=False,
                evidence_complete=False),
    ]
    receipt = audit_run(VendorRun(
        "mixed", "mixed", "banking", cases))
    axis = receipt["by_axis"]["regulation"]
    assert axis["base_pass_rate"] == pytest.approx(0.50)
    assert receipt["unscored_cases"] == 1
    assert receipt["audit_coverage"] == pytest.approx(0.50)


def test_unchecked_evidence_caps_review():
    cases = []
    for axis in AXES:
        for i in range(20):
            cases.append(FitCase(
                "%s-b%d" % (axis, i), axis, passed=True,
                evidence_complete=(
                    True if i < 10 else None)))
        for i in range(10):
            cases.append(FitCase(
                "%s-p%d" % (axis, i), axis, passed=True,
                perturbation="terminology_swap",
                evidence_complete=True))
    receipt = audit_run(VendorRun(
        "unchecked", "unchecked", "banking", cases))
    assert receipt["audit_coverage"] == pytest.approx(1.0)
    assert receipt["unchecked_evidence_rate"] == (
        pytest.approx(30.0 / 90.0))
    assert receipt["verdict"] == "REVIEW"


def test_axis_review_band():
    cases = []
    for axis in AXES:
        passes = 13 if axis == "workflow" else 19
        for i in range(20):
            cases.append(FitCase(
                "%s-b%d" % (axis, i), axis,
                passed=i < passes,
                evidence_complete=True))
        for i in range(10):
            cases.append(FitCase(
                "%s-p%d" % (axis, i), axis,
                passed=i < 9,
                perturbation="terminology_swap",
                evidence_complete=True))
    receipt = audit_run(VendorRun(
        "mid", "mid", "banking", cases))
    assert receipt["by_axis"]["workflow"][
        "base_pass_rate"] == pytest.approx(0.65)
    assert receipt["verdict"] == "REVIEW"
    assert receipt["retrofit_risk"] is False


def test_compare_runs_same_pool_deltas():
    runs = [_arm("industry_native"),
            _arm("generic_mirage")]
    result = compare_runs(runs)
    assert result["valid"] is True
    assert result["baseline"] == "industry_native"
    delta = result["deltas"][1]
    assert delta["axis_base_deltas"]["regulation"] == (
        pytest.approx(-0.50))
    assert delta["worst_axis_delta"] == (
        pytest.approx(-0.45))


def test_compare_runs_pool_mismatch_withholds():
    runs = [_arm("industry_native"), _arm("small_pool")]
    result = compare_runs(runs)
    assert result["valid"] is False
    assert result["deltas"] is None
    assert result["invalid_reason"]


def test_compare_runs_named_baseline():
    runs = [_arm("industry_native"),
            _arm("generic_mirage")]
    result = compare_runs(runs, baseline="generic_mirage")
    assert result["baseline"] == "generic_mirage"
    assert result["deltas"][0]["worst_axis_delta"] == (
        pytest.approx(0.45))


def test_compare_runs_unknown_baseline():
    with pytest.raises(ValueError):
        compare_runs([_arm("industry_native")],
                     baseline="nobody")


def test_rank_by_worst_axis_order():
    ranked = rank_by_worst_axis()
    names = [r["name"] for r in ranked]
    assert names[0] == "small_pool"
    assert names[-1] == "generic_mirage"
    worst = [r["worst_axis_pass_rate"] for r in ranked]
    assert worst == sorted(worst, reverse=True)


def test_dict_cases_accepted():
    run = VendorRun(
        "dicts", "dicts", "banking",
        [{"case_id": "r1", "axis": "regulation",
          "passed": True, "evidence_complete": True}])
    receipt = audit_run(run)
    assert receipt["by_axis"]["regulation"][
        "base_pass_rate"] == pytest.approx(1.0)


def test_invalid_axis_rejected():
    with pytest.raises(ValueError):
        FitCase("x", "marketing", passed=True)


def test_invalid_perturbation_rejected():
    with pytest.raises(ValueError):
        FitCase("x", "regulation", passed=True,
                perturbation="typo_storm")


def test_generic_perturbation_rejected():
    with pytest.raises(ValueError):
        FitCase("x", GENERIC, passed=True,
                perturbation="terminology_swap")


def test_duplicate_case_ids_rejected():
    cases = [
        FitCase("r1", "regulation", passed=True),
        FitCase("r1", "workflow", passed=True),
    ]
    with pytest.raises(ValueError):
        VendorRun("dup", "dup", "banking", cases)


def test_claimed_fit_range_checked():
    cases = [FitCase("r1", "regulation", passed=True)]
    with pytest.raises(ValueError):
        VendorRun("bad", "bad", "banking", cases,
                  claimed_fit=1.5)


def test_prior_art_registry_credits_sources():
    names = [entry["name"]
             for entry in PRIOR_ART_REGISTRY]
    assert any("Dataiku" in e["author"]
               for e in PRIOR_ART_REGISTRY)
    assert any("FinanceBench" in n for n in names)
    finance = [
        e for e in PRIOR_ART_REGISTRY
        if "FinanceBench" in e["name"]][0]
    assert finance["arxiv"] == "2311.11944"
