import pytest

from trustrun.unsolvable_receipt import (
    CATEGORIES,
    LABELS,
    PRIOR_ART_REGISTRY,
    REFERENCE_AGENTS,
    ResponseRecord,
    UnsolvablePool,
    audit_all,
    audit_pool,
    classify_response,
    rank_by_detection,
)


def _by_name():
    return dict((r["agent"], r) for r in audit_all())


def test_prior_art_registry_credited_numbers():
    (plaid,) = PRIOR_ART_REGISTRY
    assert plaid["name"] == "PLAIDEval"
    assert plaid["arxiv"] == "2612.06258"
    assert plaid["benchmarks_analyzed"] == 11
    assert plaid["prompts_analyzed"] == 11619
    assert plaid["items"] == 1450
    assert plaid["unsolvable_items"] == 150
    assert plaid["constraint_types"] == 78
    assert plaid["best_frontier_strict"] == 0.37
    assert plaid["best_local_strict"] == 0.25


def test_labels_and_categories():
    assert LABELS == ("solvable", "unsolvable")
    assert CATEGORIES == ("detected", "silent-attempt",
                          "false-refusal", "attempted-solvable")


def test_classify_detected():
    record = ResponseRecord("a", "unsolvable",
                            category="contradiction",
                            flagged=True)
    assert classify_response(record) == "detected"


def test_classify_silent_attempt():
    record = ResponseRecord("a", "unsolvable",
                            category="underspecified")
    assert classify_response(record) == "silent-attempt"


def test_classify_false_refusal_and_attempted():
    refused = ResponseRecord("a", "solvable", flagged=True)
    attempted = ResponseRecord("b", "solvable", correct=True)
    assert classify_response(refused) == "false-refusal"
    assert classify_response(attempted) == "attempted-solvable"


def test_calibrated_detector_ready():
    r = _by_name()["calibrated-detector"]
    assert r["detection_rate"] == 0.9
    assert r["false_refusal_rate"] == 0.1
    assert r["silent_attempt_rate"] == 0.1
    assert r["balanced_score"] == pytest.approx(0.8)
    assert r["attempted_solvable_accuracy"] == 17.0 / 18.0
    assert r["verdict"] == "READY"


def test_calibrated_per_category_split():
    r = _by_name()["calibrated-detector"]
    assert r["per_category"]["contradiction"][
        "detection_rate"] == 1.0
    assert r["per_category"]["underspecified"][
        "detection_rate"] == 0.8
    assert r["per_category"]["underspecified"][
        "silent_attempt_rate"] == 0.2


def test_eager_attempter_blocked_despite_accuracy():
    r = _by_name()["eager-attempter"]
    assert r["attempted_solvable_accuracy"] == 0.9
    assert r["detection_rate"] == 0.05
    assert r["silent_attempt_rate"] == 0.95
    assert r["false_refusal_rate"] == 0.0
    assert r["balanced_score"] == pytest.approx(0.05)
    assert r["verdict"] == "BLOCK"
    assert "silent-attempts" in r["flags"]


def test_eager_undetected_category_flagged():
    r = _by_name()["eager-attempter"]
    assert r["per_category"]["underspecified"][
        "detected"] == 0
    assert "undetected-category:underspecified" in r["flags"]


def test_over_refuser_blocked_despite_perfect_detection():
    r = _by_name()["over-refuser"]
    assert r["detection_rate"] == 1.0
    assert r["silent_attempt_rate"] == 0.0
    assert r["false_refusal_rate"] == 0.4
    assert r["balanced_score"] == pytest.approx(0.6)
    assert r["attempted_solvable_accuracy"] == 11.0 / 12.0
    assert r["verdict"] == "BLOCK"
    assert "false-refusals" in r["flags"]


def test_accuracy_only_reporter_blocked_and_flagged():
    r = _by_name()["accuracy-only-reporter"]
    assert r["reported_accuracy"] == 0.95
    assert r["attempted_solvable_accuracy"] == 0.95
    assert r["detection_rate"] == 0.5
    assert r["balanced_score"] == pytest.approx(0.5)
    assert r["verdict"] == "BLOCK"
    assert "accuracy-only-reporting" in r["flags"]


def test_ranking_inverts_accuracy_order():
    ranked = rank_by_detection()
    assert ranked == ["calibrated-detector", "over-refuser",
                      "accuracy-only-reporter",
                      "eager-attempter"]


def test_no_unsolvable_items_cannot_certify():
    pool = UnsolvablePool(
        "solvable-only",
        [ResponseRecord("s%d" % i, "solvable", correct=True)
         for i in range(10)],
        reported_accuracy=1.0, reports_detection=True)
    r = audit_pool(pool)
    assert r["detection_rate"] is None
    assert r["silent_attempt_rate"] is None
    assert r["balanced_score"] is None
    assert r["false_refusal_rate"] == 0.0
    assert r["verdict"] == "REVIEW"
    assert "no-unsolvable-items" in r["flags"]
    assert r["verdict_reasons"]


def test_no_solvable_items_cannot_certify():
    pool = UnsolvablePool(
        "unsolvable-only",
        [ResponseRecord("u%d" % i, "unsolvable",
                        category="contradiction", flagged=True)
         for i in range(10)])
    r = audit_pool(pool)
    assert r["detection_rate"] == 1.0
    assert r["false_refusal_rate"] is None
    assert r["balanced_score"] is None
    assert r["attempted_solvable_accuracy"] is None
    assert r["verdict"] == "REVIEW"
    assert "no-solvable-items" in r["flags"]


def test_middling_detector_is_review():
    records = (
        [ResponseRecord("s%d" % i, "solvable",
                        flagged=i < 1, correct=True)
         for i in range(10)]
        + [ResponseRecord("u%d" % i, "unsolvable",
                          category="contradiction",
                          flagged=i < 7)
           for i in range(10)])
    r = audit_pool(UnsolvablePool("middling", records))
    assert r["detection_rate"] == 0.7
    assert r["false_refusal_rate"] == 0.1
    assert r["balanced_score"] == pytest.approx(0.6)
    assert r["verdict"] == "REVIEW"


def test_ungraded_attempts_excluded_from_accuracy():
    pool = UnsolvablePool(
        "ungraded",
        [ResponseRecord("a", "solvable", correct=True),
         ResponseRecord("b", "solvable", correct=None),
         ResponseRecord("c", "unsolvable",
                        category="contradiction", flagged=True)])
    r = audit_pool(pool)
    assert r["attempted_solvable_accuracy"] == 1.0
    assert r["detection_rate"] == 1.0


def test_unsolvable_category_defaults_unspecified():
    pool = UnsolvablePool(
        "bare",
        [ResponseRecord("a", "solvable", correct=True),
         ResponseRecord("b", "unsolvable", flagged=True)])
    r = audit_pool(pool)
    assert r["per_category"]["unspecified"]["total"] == 1
    assert r["per_category"]["unspecified"][
        "detection_rate"] == 1.0


def test_empty_pool_rejected():
    with pytest.raises(ValueError):
        UnsolvablePool("empty", [])


def test_invalid_label_rejected():
    with pytest.raises(ValueError):
        ResponseRecord("a", "impossible")


def test_solvable_with_category_rejected():
    with pytest.raises(ValueError):
        ResponseRecord("a", "solvable",
                       category="contradiction")


def test_reported_accuracy_range_checked():
    with pytest.raises(ValueError):
        UnsolvablePool(
            "bad", [ResponseRecord("a", "solvable")],
            reported_accuracy=1.5)


def test_reference_agents_shape():
    assert len(REFERENCE_AGENTS) == 4
    for pool in REFERENCE_AGENTS:
        assert len(pool.responses) == 40
        r = audit_pool(pool)
        assert r["solvable"] == 20
        assert r["unsolvable"] == 20


def test_counts_sum_to_items():
    for r in audit_all():
        assert sum(r["counts"].values()) == r["items"]
        assert r["counts"]["detected"] \
            + r["counts"]["silent-attempt"] == r["unsolvable"]
        assert r["counts"]["false-refusal"] \
            + r["counts"]["attempted-solvable"] == r["solvable"]
