"""Tests for the view miss receipt.

Reference arms are deterministic synthetic stub
arms with round counts, so every rate asserted
here can be checked by hand. They are not
measurements of any model or harness.
"""

import pytest

from trustrun.view_miss_receipt import (
    PRIOR_ART_REGISTRY,
    SearchRecord,
    SearchRun,
    audit_run,
    compare_runs,
    rank_by_view_coverage,
    reference_arms,
)


def _arm(name):
    for run in reference_arms():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_run(_arm(name))


def _records(count, harness="harness-a", **overrides):
    """count identical clean records, overridable."""
    fields = {
        "page_found": True,
        "view_captured": True,
        "answer_correct": True,
        "exact_match": True,
        "perturbations": (True, True),
        "reference_count": 3,
        "source_alive": True,
    }
    fields.update(overrides)
    return [
        SearchRecord(
            "task-%02d" % (i + 1), harness, **fields)
        for i in range(count)]


def test_reference_arm_verdicts():
    verdicts = dict(
        (r.name, audit_run(r)["verdict"])
        for r in reference_arms())
    assert verdicts == {
        "clean_ready": "READY",
        "view_miss_heavy": "BLOCK",
        "harness_flip": "BLOCK",
        "brittle_exact_match": "BLOCK",
        "single_reference_fragile": "BLOCK",
        "inflated_claim": "BLOCK",
        "small_pool": "REVIEW",
        "page_never_found": "BLOCK",
    }


def test_clean_ready_exact_numbers():
    receipt = _receipt("clean_ready")
    pooled = receipt["pooled"]
    assert receipt["blocks"] == []
    assert receipt["reviews"] == []
    assert pooled["tasks"] == 40
    assert pooled["records"] == 40
    assert pooled["page_hit_rate"] == 38 / 40.0
    assert pooled["labeled_page_hits"] == 38
    assert pooled["view_missed"] == 2
    assert pooled["view_miss_rate"] == (
        1.0 - 36 / 38.0)
    assert pooled["answer_accuracy"] == 34 / 40.0
    assert pooled[
        "accuracy_given_view_captured"] == 34 / 36.0
    assert pooled[
        "accuracy_given_view_missed"] == 0.0
    assert pooled["accuracy_given_no_page"] == 0.0
    assert pooled["exact_match_rate"] == 32 / 40.0
    assert pooled["judge_rescued_records"] == 2
    assert pooled["judge_rescue_rate"] == 2 / 34.0
    assert pooled["perturbation_trials"] == 64
    assert pooled["perturbation_flips"] == 2
    assert pooled["exact_match_brittleness"] == (
        2 / 64.0)
    assert pooled["single_reference_share"] == (
        16 / 40.0)
    assert pooled["dead_source_share"] == 0.0
    assert pooled["harness_flips"] == []


def test_view_miss_heavy_blocks_on_miss_not_page():
    receipt = _receipt("view_miss_heavy")
    pooled = receipt["pooled"]
    assert pooled["page_hit_rate"] == 38 / 40.0
    assert pooled["view_miss_rate"] == 0.5
    assert pooled["view_missed"] == 19
    assert pooled["answer_accuracy"] == 22 / 40.0
    assert pooled[
        "accuracy_given_view_captured"] == 18 / 19.0
    assert pooled[
        "accuracy_given_view_missed"] == 4 / 19.0
    assert any(
        "view-miss rate 0.5000" in block
        for block in receipt["blocks"])


def test_harness_flip_named_with_both_rankings():
    receipt = _receipt("harness_flip")
    pooled = receipt["pooled"]
    assert pooled["records"] == 80
    assert pooled["tasks"] == 40
    by_harness = pooled["by_harness"]
    assert by_harness["harness-a"][
        "answer_accuracy"] == 34 / 40.0
    assert by_harness["harness-a"][
        "view_capture_rate"] == 24 / 40.0
    assert by_harness["harness-b"][
        "answer_accuracy"] == 32 / 40.0
    assert by_harness["harness-b"][
        "view_capture_rate"] == 36 / 38.0
    flips = pooled["harness_flips"]
    assert len(flips) == 1
    assert flips[0]["harness_a"] == "harness-a"
    assert flips[0]["harness_b"] == "harness-b"
    assert any(
        "harness ranking flip" in block
        for block in receipt["blocks"])
    # Single-reference share counts tasks, so two
    # harnesses over 40 tasks do not dilute it.
    assert pooled["single_reference_share"] == (
        16 / 40.0)


def test_brittle_exact_match_blocks_on_scorer():
    receipt = _receipt("brittle_exact_match")
    pooled = receipt["pooled"]
    assert pooled["answer_accuracy"] == 36 / 40.0
    assert pooled["exact_match_rate"] == 34 / 40.0
    assert pooled["perturbation_trials"] == 68
    assert pooled["perturbation_flips"] == 54
    assert pooled["exact_match_brittleness"] == (
        54 / 68.0)
    assert len(receipt["blocks"]) == 1
    assert "brittleness" in receipt["blocks"][0]


def test_single_reference_fragile_blocks():
    receipt = _receipt("single_reference_fragile")
    pooled = receipt["pooled"]
    assert pooled["single_reference_tasks"] == 38
    assert pooled["single_reference_share"] == (
        38 / 40.0)
    assert pooled["view_miss_rate"] == (
        1.0 - 36 / 38.0)
    assert len(receipt["blocks"]) == 1
    assert "single-reference" in receipt["blocks"][0]


def test_inflated_claim_conflation_named():
    receipt = _receipt("inflated_claim")
    assert receipt["verdict"] == "BLOCK"
    assert any(
        block.startswith("conflation:")
        and "page_hit_rate" in block
        and "answer_accuracy is 0.8500" in block
        for block in receipt["blocks"])


def test_small_pool_coverage_review():
    receipt = _receipt("small_pool")
    assert receipt["verdict"] == "REVIEW"
    assert receipt["blocks"] == []
    assert receipt["pooled"][
        "answer_accuracy"] == 1.0
    assert len(receipt["reviews"]) == 3


def test_page_never_found_blocks_on_discovery():
    receipt = _receipt("page_never_found")
    pooled = receipt["pooled"]
    assert pooled["page_hit_rate"] == 4 / 40.0
    assert pooled["labeled_page_hits"] == 4
    assert pooled["answer_accuracy"] == 5 / 40.0
    assert any(
        "page-hit rate 0.1000" in block
        for block in receipt["blocks"])


def test_unlabeled_view_is_undefined_not_zero():
    run = SearchRun(
        "unlabeled",
        _records(40, view_captured=None),
        synthetic=True)
    receipt = audit_run(run)
    pooled = receipt["pooled"]
    assert pooled["view_miss_rate"] is None
    assert pooled["view_capture_rate"] is None
    assert pooled["view_unlabeled_share"] == 1.0
    assert receipt["verdict"] == "REVIEW"
    assert any(
        "undefined, not zero" in review
        for review in receipt["reviews"])


def test_no_page_hits_view_rate_undefined():
    run = SearchRun(
        "no_hits",
        _records(
            40, page_found=False,
            view_captured=False,
            answer_correct=False,
            exact_match=False, perturbations=()),
        synthetic=True)
    pooled = audit_run(run)["pooled"]
    assert pooled["page_hit_rate"] == 0.0
    assert pooled["view_miss_rate"] is None
    assert pooled[
        "accuracy_given_view_captured"] is None
    assert pooled["accuracy_given_no_page"] == 0.0


def test_accuracy_without_view_blocks():
    # Every view missed, every answer right: the
    # pool cannot be testing evidence capture.
    run = SearchRun(
        "guessing",
        _records(40, view_captured=False),
        synthetic=True)
    receipt = audit_run(run)
    assert receipt["pooled"][
        "accuracy_given_view_missed"] == 1.0
    assert any(
        "without" in block
        and "evidence" in block
        for block in receipt["blocks"])


def test_dead_source_share_blocks():
    records = _records(35) + [
        SearchRecord(
            "task-%02d" % (i + 36), "harness-a",
            True, True, True, True, (True, True),
            reference_count=3, source_alive=False)
        for i in range(5)]
    receipt = audit_run(SearchRun(
        "dead", records, synthetic=True))
    assert receipt["pooled"][
        "dead_source_share"] == 5 / 40.0
    assert any(
        "dead-source share" in block
        for block in receipt["blocks"])


def test_em_judge_ranking_flip_reviews():
    # harness-a wins EM, harness-b wins judged
    # accuracy, view coverage equal: scorer flip.
    a = _records(40, harness="harness-a")
    b = []
    for i in range(40):
        em = i < 20
        b.append(SearchRecord(
            "task-%02d" % (i + 1), "harness-b",
            True, True, True, em,
            (True, True) if em else (),
            reference_count=3, source_alive=True))
    # harness-a drops 8 answers to incorrect so
    # its judged accuracy falls below b while
    # its EM rate stays above.
    a = a[:32] + [
        SearchRecord(
            "task-%02d" % (i + 33), "harness-a",
            True, True, False, False, (),
            reference_count=3, source_alive=True)
        for i in range(8)]
    receipt = audit_run(SearchRun(
        "scorer_flip", a + b, synthetic=True))
    pooled = receipt["pooled"]
    assert pooled["harness_flips"] == []
    assert len(pooled["em_judge_flips"]) == 1
    assert any(
        "scorer ranking flip" in review
        for review in receipt["reviews"])


def test_flip_untestable_on_different_task_sets():
    a = _records(40, harness="harness-a")
    b = [
        SearchRecord(
            "other-%02d" % (i + 1), "harness-b",
            True, True, True, True, (True, True),
            reference_count=3, source_alive=True)
        for i in range(40)]
    receipt = audit_run(SearchRun(
        "disjoint", a + b, synthetic=True))
    pooled = receipt["pooled"]
    assert pooled["harness_flips"] == []
    assert len(pooled["flip_untestable_pairs"]) == 1
    assert any(
        "untestable" in review
        for review in receipt["reviews"])


def test_no_flip_within_margin():
    # Accuracy differs by one task in 40 (0.025,
    # past margin) but view capture is identical,
    # so no opposite order exists.
    a = _records(40, harness="harness-a")
    b = _records(39, harness="harness-b") + [
        SearchRecord(
            "task-40", "harness-b",
            True, True, False, False, (),
            reference_count=3, source_alive=True)]
    pooled = audit_run(SearchRun(
        "near", a + b, synthetic=True))["pooled"]
    assert pooled["harness_flips"] == []
    assert pooled["em_judge_flips"] == []


def test_plain_inflated_claim_gap():
    run = SearchRun(
        "inflated",
        _arm("clean_ready").records,
        claimed={"answer_accuracy": 0.99},
        synthetic=True)
    receipt = audit_run(run)
    assert any(
        "claimed answer_accuracy 0.9900" in block
        for block in receipt["blocks"])


def test_view_miss_claim_understated_blocks():
    run = SearchRun(
        "understated",
        _arm("view_miss_heavy").records,
        claimed={"view_miss_rate": 0.05},
        synthetic=True)
    receipt = audit_run(run)
    assert any(
        "misses understated" in block
        for block in receipt["blocks"])


def test_honest_headline_label_passes():
    run = SearchRun(
        "honest",
        _arm("clean_ready").records,
        claimed={
            "headline": 0.95,
            "headline_label": "page_hit_rate",
        },
        synthetic=True)
    receipt = audit_run(run)
    assert receipt["verdict"] == "READY"


def test_claimed_unmeasured_quantity_reviews():
    run = SearchRun(
        "unmeasured",
        _records(40, view_captured=None),
        claimed={"view_capture_rate": 0.90},
        synthetic=True)
    receipt = audit_run(run)
    assert any(
        "untestable here" in review
        for review in receipt["reviews"])


def test_reference_inconsistency_review():
    a = _records(40, harness="harness-a")
    b = _records(
        40, harness="harness-b", reference_count=1)
    receipt = audit_run(SearchRun(
        "inconsistent", a + b, synthetic=True))
    assert receipt["pooled"][
        "reference_inconsistent_tasks"]
    assert any(
        "reference count disagrees" in review
        for review in receipt["reviews"])


def test_validation_rejects_bad_inputs():
    with pytest.raises(ValueError):
        # View captured without the page.
        SearchRecord(
            "task-01", "harness-a",
            False, True, False)
    with pytest.raises(ValueError):
        # Exact match on an incorrect answer.
        SearchRecord(
            "task-01", "harness-a",
            True, True, False, exact_match=True)
    with pytest.raises(ValueError):
        # Perturbations without an exact match.
        SearchRecord(
            "task-01", "harness-a",
            True, True, True, exact_match=False,
            perturbations=(True,))
    with pytest.raises(ValueError):
        SearchRecord(
            "task-01", "harness-a",
            True, True, True, reference_count=0)
    with pytest.raises(ValueError):
        SearchRecord(
            "task-01", "harness-a",
            "yes", True, True)
    with pytest.raises(ValueError):
        # Duplicate task/harness pair.
        SearchRun("dup", _records(2)[:1] * 2)
    with pytest.raises(ValueError):
        SearchRun("empty", [])
    with pytest.raises(ValueError):
        SearchRun(
            "bad_claim", _records(1),
            claimed={"accuracy": 0.9})
    with pytest.raises(ValueError):
        # Headline without a label.
        SearchRun(
            "unlabelled", _records(1),
            claimed={"headline": 0.9})
    with pytest.raises(ValueError):
        SearchRun(
            "bad_label", _records(1),
            claimed={
                "headline": 0.9,
                "headline_label": "vibes",
            })
    with pytest.raises(ValueError):
        SearchRun(
            "bad_rate", _records(1),
            claimed={"answer_accuracy": 1.5})


def test_dict_input_accepted():
    run = {
        "name": "dict_run",
        "records": [
            {
                "task_id": "task-%02d" % (i + 1),
                "harness_id": "harness-a",
                "page_found": True,
                "view_captured": True,
                "answer_correct": True,
                "exact_match": True,
                "perturbations": [True, True],
                "reference_count": 3,
                "source_alive": True,
            }
            for i in range(40)],
        "synthetic": True,
    }
    receipt = audit_run(run)
    assert receipt["verdict"] == "READY"
    assert receipt["pooled"]["tasks"] == 40


def test_compare_runs_matched_pool_deltas():
    clean = _arm("clean_ready")
    heavy = SearchRun(
        "heavy_same_pool",
        _arm("view_miss_heavy").records,
        synthetic=True)
    entries = compare_runs([clean, heavy])
    assert entries[0]["pool_match"] is True
    assert entries[0]["deltas"][
        "view_miss_rate"] == 0.0
    assert entries[1]["pool_match"] is True
    assert entries[1]["deltas"][
        "view_miss_rate"] == pytest.approx(
            0.5 - (1.0 - 36 / 38.0))
    assert entries[1]["deltas"][
        "page_hit_rate"] == 0.0


def test_compare_runs_mismatch_withholds_deltas():
    entries = compare_runs(
        [_arm("clean_ready"), _arm("small_pool")])
    assert entries[1]["pool_match"] is False
    assert entries[1]["deltas"] is None
    assert entries[1]["pool_mismatches"]


def test_rank_by_view_coverage_order():
    ranked = rank_by_view_coverage()
    names = [r["name"] for r in ranked]
    # Zero view-miss first; the 0.50 view-miss
    # arm last however good its page-hit rate.
    assert names[0] == "small_pool"
    assert names[-1] == "view_miss_heavy"
    assert names.index("clean_ready") < names.index(
        "harness_flip")
    assert names.index("harness_flip") < names.index(
        "page_never_found")


def test_prior_art_registry_credited():
    sources = [
        entry["source"]
        for entry in PRIOR_ART_REGISTRY]
    assert "arXiv:2612.02456" in sources
    assert "arXiv:2609.38670" in sources
    for entry in PRIOR_ART_REGISTRY:
        assert entry["owns"]
        assert entry["not_claimed"]
    receipt = _receipt("clean_ready")
    assert receipt["prior_art"] is (
        PRIOR_ART_REGISTRY)
