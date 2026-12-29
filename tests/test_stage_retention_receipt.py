import pytest

from trustrun.stage_retention_receipt import (
    RetentionCell,
    StageRetentionRun,
    audit_run,
    compare_runs,
    rank_by_retention,
    reference_runs,
)


def _by_name():
    return {r.name: audit_run(r)
            for r in reference_runs()}


def _cell(stage, index, domain, score, **kw):
    kw.setdefault("sample_size", 500)
    kw.setdefault(
        "benchmark_version", "%s-v1" % domain)
    kw.setdefault("slice_id", "%s-heldout" % domain)
    if score is None:
        kw.pop("sample_size")
    return RetentionCell(
        stage, index, domain, score=score, **kw)


def test_reference_verdicts():
    receipts = _by_name()
    assert receipts["clean_cascade"][
        "verdict"] == "READY"
    assert receipts["catastrophic_forgetting"][
        "verdict"] == "BLOCK"
    assert receipts[
        "final_average_masks_collapse"][
            "verdict"] == "BLOCK"
    assert receipts["missing_intermediate_cells"][
        "verdict"] == "REVIEW"
    assert receipts["missing_final_cell"][
        "verdict"] == "BLOCK"
    assert receipts["benchmark_version_swap"][
        "verdict"] == "BLOCK"
    assert receipts[
        "inflated_no_degradation_claim"][
            "verdict"] == "BLOCK"
    assert receipts["small_noisy_matrix"][
        "verdict"] == "REVIEW"


def test_clean_cascade_numbers():
    stats = _by_name()["clean_cascade"]["stats"]
    assert stats["final_average"] == pytest.approx(
        0.745)
    assert stats["diagonal_average"] == (
        pytest.approx(0.755))
    # Backward transfer excludes swe, trained
    # at the final stage: (-0.02-0.01-0.01)/3.
    assert stats["backward_transfer"] == (
        pytest.approx(-0.04 / 3.0))
    assert stats["backward_transfer_domains"] == 3
    assert stats["mean_forgetting"] == (
        pytest.approx(0.04 / 3.0))
    assert stats["worst_forgetting"] == (
        pytest.approx(0.02))
    assert stats["worst_forgetting_domain"] == (
        "instruction")
    assert stats["coverage_rate"] == 1.0
    assert stats["degraded_pairs"] == 0
    assert stats["adjacent_pairs_measured"] == 6


def test_clean_retention_ratio_excludes_untrained():
    stats = _by_name()["clean_cascade"]["stats"]
    # swe was trained at the final stage; its
    # pre-training baseline is not retained
    # competence and must not inflate the ratio.
    assert stats["per_domain"]["swe"][
        "retention_ratio"] is None
    assert stats["per_domain"]["swe"][
        "forgetting"] is None
    expected = (0.80 / 0.82 + 0.77 / 0.78
                + 0.79 / 0.80) / 3.0
    assert stats["mean_retention_ratio"] == (
        pytest.approx(expected))


def test_catastrophic_numbers():
    receipt = _by_name()["catastrophic_forgetting"]
    stats = receipt["stats"]
    assert stats["worst_forgetting"] == (
        pytest.approx(0.33))
    assert stats["mean_forgetting"] == (
        pytest.approx(0.12))
    assert stats["backward_transfer"] == (
        pytest.approx(-0.12))
    drop = stats["worst_adjacent_drop"]
    assert drop["domain_id"] == "math"
    assert drop["from_stage_id"] == "math_rl"
    assert drop["to_stage_id"] == "code_rl"
    assert drop["drop"] == pytest.approx(0.28)
    assert any("collapsed" in b
               for b in receipt["blocks"])


def test_masking_named():
    receipt = _by_name()[
        "final_average_masks_collapse"]
    assert receipt["stats"]["final_average"] == (
        pytest.approx(0.855))
    assert any("masking" in b
               for b in receipt["blocks"])


def test_missing_intermediate_coverage():
    receipt = _by_name()[
        "missing_intermediate_cells"]
    stats = receipt["stats"]
    assert stats["coverage_rate"] == pytest.approx(
        0.9)
    assert len(stats["missing_cells"]) == 2
    assert stats["final_average"] == pytest.approx(
        0.745)
    assert any("missing" in r
               for r in receipt["reviews"])


def test_missing_final_undefined_not_zero():
    receipt = _by_name()["missing_final_cell"]
    stats = receipt["stats"]
    assert stats["final_average"] is None
    assert stats["final_average_measured"] == (
        pytest.approx(2.21 / 3.0))
    assert stats["per_domain"]["math"][
        "forgetting"] is None
    assert any("final cell missing" in b
               for b in receipt["blocks"])


def test_version_swap_blocks():
    receipt = _by_name()["benchmark_version_swap"]
    assert any("not comparable" in b
               for b in receipt["blocks"])


def test_slice_swap_blocks():
    cells = []
    for index, stage in enumerate(
            ("a", "b", "c")):
        for domain in ("x", "y", "z"):
            cells.append(_cell(
                stage, index, domain, 0.80,
                slice_id=(
                    "new-slice"
                    if domain == "x" and index == 2
                    else "%s-heldout" % domain)))
    receipt = audit_run(StageRetentionRun(
        "slice", cells,
        trained_at={"x": 0, "y": 1, "z": 2}))
    assert receipt["verdict"] == "BLOCK"
    assert any("slices" in b
               for b in receipt["blocks"])


def test_no_degradation_claim_checked():
    receipt = _by_name()[
        "inflated_no_degradation_claim"]
    assert receipt["stats"]["worst_forgetting"] == (
        pytest.approx(0.08))
    assert any("no_degradation" in b
               for b in receipt["blocks"])


def test_rarely_degrade_claim_false():
    run = [r for r in reference_runs()
           if r.name == "catastrophic_forgetting"][0]
    run.claimed = {"rarely_degrade": True}
    receipt = audit_run(run)
    assert any("rarely_degrade" in b
               for b in receipt["blocks"])


def test_numeric_claim_gap_blocks():
    run = [r for r in reference_runs()
           if r.name == "clean_cascade"][0]
    run.claimed = {"final_average": 0.90}
    receipt = audit_run(run)
    assert receipt["verdict"] == "BLOCK"
    assert any("claimed final_average" in b
               for b in receipt["blocks"])


def test_claimed_undefined_blocks():
    run = [r for r in reference_runs()
           if r.name == "missing_final_cell"][0]
    run.claimed = {"final_average": 0.74}
    receipt = audit_run(run)
    assert any("undefined" in b
               for b in receipt["blocks"])


def test_headline_conflation_named():
    run = [r for r in reference_runs()
           if r.name == "clean_cascade"][0]
    # Headline labelled retention but carrying
    # the final average value.
    run.claimed = {
        "headline": 0.745,
        "headline_label": "retention",
    }
    receipt = audit_run(run)
    assert receipt["verdict"] == "BLOCK"
    assert any("conflation" in b
               and "final_average" in b
               for b in receipt["blocks"])


def test_honest_headline_passes():
    run = [r for r in reference_runs()
           if r.name == "clean_cascade"][0]
    ratio = audit_run(run)["stats"][
        "mean_retention_ratio"]
    run.claimed = {
        "headline": round(ratio, 4),
        "headline_label": "retention",
    }
    assert audit_run(run)["verdict"] == "READY"


def test_small_noisy_reviews():
    receipt = _by_name()["small_noisy_matrix"]
    text = " ".join(receipt["reviews"])
    assert "2 stages" in text
    assert "2 domains" in text
    assert "sample size 25" in text


def test_missing_sample_size_reviews():
    cells = []
    for index, stage in enumerate(("a", "b", "c")):
        for domain in ("x", "y", "z"):
            cells.append(RetentionCell(
                stage, index, domain, score=0.80,
                benchmark_version="%s-v1" % domain))
    receipt = audit_run(StageRetentionRun(
        "nosize", cells,
        trained_at={"x": 0, "y": 1, "z": 2}))
    assert receipt["verdict"] == "REVIEW"
    assert any("no sample size" in r
               for r in receipt["reviews"])


def test_missing_version_reviews():
    cells = []
    for index, stage in enumerate(("a", "b", "c")):
        for domain in ("x", "y", "z"):
            cells.append(RetentionCell(
                stage, index, domain, score=0.80,
                sample_size=500))
    receipt = audit_run(StageRetentionRun(
        "noversion", cells,
        trained_at={"x": 0, "y": 1, "z": 2}))
    assert receipt["verdict"] == "REVIEW"
    assert any("no benchmark version" in r
               for r in receipt["reviews"])


def test_no_trained_at_reviews_diagonal():
    run = [r for r in reference_runs()
           if r.name == "clean_cascade"][0]
    run.trained_at = {}
    run.claimed = {}
    receipt = audit_run(run)
    assert receipt["stats"]["backward_transfer"] \
        is None
    assert any("no diagonal" in r
               for r in receipt["reviews"])


def test_stage_index_gap_reviews():
    cells = []
    for index, stage in enumerate(("a", "c")):
        real_index = index * 2
        for domain in ("x", "y", "z"):
            cells.append(_cell(
                stage, real_index, domain, 0.80))
    receipt = audit_run(StageRetentionRun(
        "gap", cells,
        trained_at={"x": 0, "y": 0, "z": 0}))
    assert any("skip" in r
               for r in receipt["reviews"])


def test_forgetting_noise_flag():
    # A five-point drop on n=30 is inside
    # twice its sampling noise; the same drop
    # on n=5000 is established.
    def build(n):
        cells = []
        scores = {"x": (0.80, 0.80, 0.75),
                  "y": (0.70, 0.80, 0.80),
                  "z": (0.60, 0.70, 0.80)}
        for index, stage in enumerate(
                ("a", "b", "c")):
            for domain in ("x", "y", "z"):
                cells.append(_cell(
                    stage, index, domain,
                    scores[domain][index],
                    sample_size=n))
        return audit_run(StageRetentionRun(
            "noise", cells,
            trained_at={"x": 0, "y": 1, "z": 2}))

    small = build(30)
    assert small["stats"]["per_domain"]["x"][
        "forgetting_established"] is False
    assert any("not established" in r
               for r in small["reviews"])
    large = build(5000)
    assert large["stats"]["per_domain"]["x"][
        "forgetting_established"] is True


def test_peak_before_diagonal_ignored():
    # x scores high before it is trained, then
    # settles lower at its diagonal; the
    # pre-training peak is not forgetting.
    cells = []
    scores = {"x": (0.95, 0.80, 0.80),
              "y": (0.70, 0.80, 0.80),
              "z": (0.60, 0.70, 0.80)}
    for index, stage in enumerate(("a", "b", "c")):
        for domain in ("x", "y", "z"):
            cells.append(_cell(
                stage, index, domain,
                scores[domain][index]))
    receipt = audit_run(StageRetentionRun(
        "prediag", cells,
        trained_at={"x": 1, "y": 1, "z": 2}))
    assert receipt["stats"]["per_domain"]["x"][
        "forgetting"] == pytest.approx(0.0)


def test_dict_input():
    receipt = audit_run({
        "name": "dict_run",
        "cells": [
            {"stage_id": "a", "stage_index": 0,
             "domain_id": "x", "score": 0.8,
             "sample_size": 500,
             "benchmark_version": "x-v1"},
            {"stage_id": "b", "stage_index": 1,
             "domain_id": "x", "score": 0.8,
             "sample_size": 500,
             "benchmark_version": "x-v1"},
        ],
        "trained_at": {"x": 0},
    })
    assert receipt["name"] == "dict_run"
    assert receipt["stats"]["coverage_rate"] == 1.0


def test_duplicate_cell_rejected():
    with pytest.raises(ValueError):
        StageRetentionRun("dup", [
            _cell("a", 0, "x", 0.8),
            _cell("a", 0, "x", 0.7),
        ])


def test_stage_index_conflict_rejected():
    with pytest.raises(ValueError):
        StageRetentionRun("conflict", [
            _cell("a", 0, "x", 0.8),
            _cell("a", 1, "y", 0.8),
        ])
    with pytest.raises(ValueError):
        StageRetentionRun("conflict2", [
            _cell("a", 0, "x", 0.8),
            _cell("b", 0, "y", 0.8),
        ])


def test_score_range_rejected():
    with pytest.raises(ValueError):
        _cell("a", 0, "x", 1.2)
    with pytest.raises(ValueError):
        _cell("a", 0, "x", -0.1)
    with pytest.raises(ValueError):
        _cell("a", 0, "x", True)


def test_sample_size_without_score_rejected():
    with pytest.raises(ValueError):
        RetentionCell(
            "a", 0, "x", score=None,
            sample_size=100)


def test_unknown_fields_rejected():
    with pytest.raises(ValueError):
        audit_run({"name": "x", "cells": [],
                   "bogus": 1})
    run = reference_runs()[0]
    with pytest.raises(ValueError):
        StageRetentionRun(
            "x", run.cells,
            claimed={"bogus": 0.5})
    with pytest.raises(ValueError):
        StageRetentionRun(
            "x", run.cells,
            trained_at={"nope": 0})


def test_headline_needs_label():
    run = reference_runs()[0]
    with pytest.raises(ValueError):
        StageRetentionRun(
            "x", run.cells,
            claimed={"headline": 0.9})
    with pytest.raises(ValueError):
        StageRetentionRun(
            "x", run.cells,
            claimed={"headline": 0.9,
                     "headline_label": "vibes"})


def test_compare_runs_match_and_mismatch():
    runs = reference_runs()
    clean = runs[0]
    catastrophic = runs[1]
    small = runs[-1]
    out = compare_runs(
        [clean, catastrophic, small],
        baseline=clean)
    assert out[0]["matrix_match"] is True
    assert out[0]["deltas"][
        "worst_forgetting"] == pytest.approx(0.0)
    assert out[1]["matrix_match"] is True
    assert out[1]["deltas"][
        "worst_forgetting"] == pytest.approx(0.31)
    assert out[2]["matrix_match"] is False
    assert out[2]["deltas"] is None
    assert compare_runs([]) == []


def test_rank_by_retention():
    ranked = rank_by_retention()
    names = [r["name"] for r in ranked]
    # Worst forgetting decides: the masking
    # run's high final average cannot lift it
    # above runs that kept their domains.
    assert names[-1] == "catastrophic_forgetting"
    assert names.index(
        "final_average_masks_collapse") > (
            names.index("clean_cascade"))
    assert names.index("clean_cascade") < (
            names.index(
                "inflated_no_degradation_claim"))


def test_prior_art_credited():
    receipt = _by_name()["clean_cascade"]
    names = [p["name"]
             for p in receipt["prior_art"]]
    assert any("Nemotron" in n for n in names)
    assert any("retention matrix" in n
               for n in names)
    assert receipt["synthetic"] is True
