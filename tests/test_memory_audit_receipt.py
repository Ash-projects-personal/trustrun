import pytest

from trustrun.memory_audit_receipt import (
    CATEGORIES,
    PRIOR_ART_REGISTRY,
    REFERENCE_AGENTS,
    ClaimRecord,
    MemoryTrace,
    audit_all,
    audit_trace,
    classify_claim,
    rank_by_traceability,
)


def _by_name():
    return dict((r["agent"], r) for r in audit_all())


def test_prior_art_registry_credited_numbers():
    (esta,) = PRIOR_ART_REGISTRY
    assert esta["name"] == "ESTA-Mem"
    assert esta["arxiv"] == "2612.05939"
    assert esta["vstar_gain_pp"] == 2.6
    assert esta["treebench_gain_pp"] == 4.2
    assert esta["memory_text_reduction_pct"] == 92.88


def test_categories():
    assert CATEGORIES == ("traced", "unlinked", "dangling")


def test_classify_traced():
    claim = ClaimRecord("c", ("obs-1",), True)
    assert classify_claim(claim, ("obs-1", "obs-2")) == "traced"


def test_classify_unlinked():
    assert classify_claim(ClaimRecord("c"), ("obs-1",)) == "unlinked"


def test_classify_dangling():
    claim = ClaimRecord("c", ("ghost",), True)
    assert classify_claim(claim, ("obs-1",)) == "dangling"


def test_classify_partial_still_traced():
    claim = ClaimRecord("c", ("obs-1", "ghost"), True)
    assert classify_claim(claim, ("obs-1",)) == "traced"


def test_event_sourced_ready():
    r = _by_name()["event-sourced"]
    assert r["trace_rate"] == 1.0
    assert r["accuracy"] == 0.9
    assert r["verdict"] == "READY"
    assert r["flags"] == []


def test_summary_memory_half_unlinked():
    r = _by_name()["summary-memory"]
    assert r["trace_rate"] == 0.5
    assert r["unlinked_rate"] == 0.5
    assert r["accuracy"] == 0.85
    assert r["verdict"] == "REVIEW"


def test_summary_drop_untraced_cost():
    r = _by_name()["summary-memory"]
    # Dropping untraced keeps 9/10 correct at half coverage.
    assert r["drop_untraced_accuracy"] == 0.9
    assert r["drop_untraced_coverage"] == 0.5
    assert r["correct_but_untraced"] == 8
    assert "correct-but-untraced" in r["flags"]


def test_dangling_blocked():
    r = _by_name()["dangling-provenance"]
    assert r["counts"]["dangling"] == 14
    assert r["dangling_rate"] == 0.7
    assert r["verdict"] == "BLOCK"
    assert "dangling-provenance" in r["flags"]


def test_accuracy_only_reporter_blocked_and_flagged():
    r = _by_name()["accuracy-only-reporter"]
    assert r["accuracy"] == 0.95
    assert r["trace_rate"] == 0.0
    assert r["verdict"] == "BLOCK"
    assert "accuracy-only-reporting" in r["flags"]


def test_ranking_inverts_accuracy_order():
    ranked = rank_by_traceability()
    assert ranked[0] == "event-sourced"
    assert ranked[-1] == "accuracy-only-reporter"


def test_orphan_observations():
    r = _by_name()["accuracy-only-reporter"]
    assert r["orphan_observation_rate"] == 1.0
    assert _by_name()["event-sourced"][
        "orphan_observation_rate"] == 0.0


def test_source_concentration_single_source():
    trace = MemoryTrace(
        "one-source",
        [ClaimRecord("c%d" % i, ("obs-1",), True)
         for i in range(4)],
        ("obs-1", "obs-2"))
    r = audit_trace(trace)
    assert r["source_concentration"] == 1.0
    assert r["orphan_observation_rate"] == 0.5


def test_partial_dangling_flagged():
    trace = MemoryTrace(
        "partial",
        [ClaimRecord("c", ("obs-1", "ghost"), True)],
        ("obs-1",))
    r = audit_trace(trace)
    assert r["partial_dangling_claims"] == 1
    assert "partial-dangling-links" in r["flags"]
    assert r["verdict"] == "READY"


def test_ungraded_claims_excluded_from_accuracy():
    trace = MemoryTrace(
        "ungraded",
        [ClaimRecord("a", ("obs-1",), True),
         ClaimRecord("b", ("obs-1",), None)],
        ("obs-1",))
    r = audit_trace(trace)
    assert r["accuracy"] == 1.0
    assert r["trace_rate"] == 1.0


def test_no_graded_claims_accuracy_none():
    trace = MemoryTrace(
        "none-graded", [ClaimRecord("a", ("obs-1",))],
        ("obs-1",))
    assert audit_trace(trace)["accuracy"] is None


def test_empty_trace_rejected():
    with pytest.raises(ValueError):
        MemoryTrace("empty", [], ("obs-1",))


def test_reported_accuracy_range_checked():
    with pytest.raises(ValueError):
        MemoryTrace("bad", [ClaimRecord("a")], (),
                    reported_accuracy=1.5)


def test_reference_agents_shape():
    assert len(REFERENCE_AGENTS) == 4
    for trace in REFERENCE_AGENTS:
        assert len(trace.claims) == 20


def test_counts_sum_to_claims():
    for r in audit_all():
        assert sum(r["counts"].values()) == r["claims"]


def test_traced_vs_untraced_accuracy_split():
    r = _by_name()["dangling-provenance"]
    assert r["traced_accuracy"] == 5.0 / 6.0
    assert r["untraced_accuracy"] == 10.0 / 14.0
