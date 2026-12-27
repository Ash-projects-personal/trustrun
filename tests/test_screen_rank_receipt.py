import pytest

from trustrun.screen_rank_receipt import (
    CandidateRecord,
    PRIOR_ART_REGISTRY,
    REFERENCE_RUNS,
    ScreeningRun,
    audit_run,
    compare_runs,
    rank_by_screening_safety,
)


def _run(name="exact-rank-control"):
    return [r for r in REFERENCE_RUNS
            if r.name == name][0]


def _receipt(name="exact-rank-control"):
    return audit_run(_run(name))


def test_prior_art_credited():
    names = [e["name"] for e in PRIOR_ART_REGISTRY]
    assert any("CATS" in n for n in names)
    cats = [e for e in PRIOR_ART_REGISTRY
            if e["arxiv"] == "2612.11019"][0]
    assert cats["submitted"] == "2026-12-07"
    assert "0.975" in cats["finding"]


def test_exact_rank_ready():
    r = _receipt()
    assert r["verdict"] == "READY"
    assert r["spearman"] == pytest.approx(1.0)
    assert r["kendall_tau"] == pytest.approx(1.0)
    assert r["top_k_overlap"] == pytest.approx(1.0)
    assert r["false_rejects"] == []
    assert r["false_advances"] == []
    assert r["reject_validation_coverage"] == 1.0
    assert r["blind_spot_capabilities"] == ()
    assert r["cutoff_margin"] == pytest.approx(0.25)
    assert r["measured_compute_saving"] == 32.0
    assert "synthetic_reference" in r["flags"]


def test_blind_spot_rejection_blocks():
    r = _receipt("blind-spot-control")
    assert r["verdict"] == "BLOCK"
    assert r["blind_spot_capabilities"] == ("safety",)
    assert "blind_spot_rejection" in r["flags"]
    # Scores are clean; the block is the missing
    # evidence, not the ranking.
    assert r["spearman"] == pytest.approx(1.0)


def test_near_tie_false_reject_blocks():
    r = _receipt("near-tie-control")
    assert r["verdict"] == "BLOCK"
    assert r["false_rejects"] == ["c04"]
    assert "near_tie_at_cutoff" in r["flags"]
    assert r["cutoff_margin"] == pytest.approx(0.01)
    # Correlation stays high while the decision errs.
    assert r["spearman"] > 0.95


def test_inflated_compute_claim_reviews():
    r = _receipt("inflated-claim-control")
    assert r["verdict"] == "REVIEW"
    assert "inflated_compute_claim" in r["flags"]
    assert r["claimed_compute_saving"] == 64.0
    assert r["measured_compute_saving"] == 32.0


def test_unvalidated_rejects_review():
    r = _receipt("unvalidated-control")
    assert r["verdict"] == "REVIEW"
    assert "rejects_mostly_unvalidated" in r["flags"]
    assert r["reject_validation_coverage"] == 0.0
    assert r["false_rejects"] == []


def test_scrambled_blocks():
    r = _receipt("scrambled-control")
    assert r["verdict"] == "BLOCK"
    assert "rank_agreement_below_block" in r["flags"]
    assert set(r["false_rejects"]) == {"c05", "c07"}
    assert set(r["false_advances"]) == {"c00", "c02"}
    assert r["discordant_pairs"] > 0


def test_compare_ranking_and_deltas():
    out = compare_runs(REFERENCE_RUNS)
    assert out["baseline"] == "exact-rank-control"
    assert out["valid_comparison"] is True
    assert out["verdict"] == "BLOCK"
    assert out["safest_run"] == "exact-rank-control"
    ranked = out["ranked_by_screening_safety"]
    assert ranked[0] == "exact-rank-control"
    assert ranked[-1] == "scrambled-control"
    assert set(out["blocked_runs"]) == {
        "blind-spot-control", "near-tie-control",
        "scrambled-control"}
    delta = out["deltas_vs_baseline"][
        "near-tie-control"]
    assert delta["false_reject_delta"] == 1
    assert rank_by_screening_safety() == ranked


def test_mismatched_pool_withholds_deltas():
    small = ScreeningRun(
        "small", _run().candidates[:5],
        pass_threshold=0.6)
    out = compare_runs([_run(), small])
    assert out["valid_comparison"] is False
    assert out["deltas_vs_baseline"] == {}
    assert "invalid_comparison" in out["flags"]


def test_unknown_baseline_rejected():
    with pytest.raises(ValueError):
        compare_runs(REFERENCE_RUNS, baseline="nope")


def test_compare_needs_two_runs():
    with pytest.raises(ValueError):
        compare_runs([_run()])


def test_duplicate_candidate_ids_rejected():
    c = CandidateRecord("a", screen_score=0.5)
    with pytest.raises(ValueError):
        ScreeningRun("x", [c, c])


def test_bad_decision_rejected():
    with pytest.raises(ValueError):
        CandidateRecord("a", decision="maybe")


def test_bool_score_rejected():
    with pytest.raises(ValueError):
        CandidateRecord("a", screen_score=True)


def test_nan_score_rejected():
    with pytest.raises(ValueError):
        CandidateRecord("a", screen_score=float("nan"))


def test_missing_candidate_id_rejected():
    with pytest.raises(ValueError):
        CandidateRecord("")


def test_nonpositive_cost_rejected():
    with pytest.raises(ValueError):
        ScreeningRun("x", [], screen_cost=0)


def test_turns_fraction_range():
    with pytest.raises(ValueError):
        ScreeningRun("x", [], turns_scored_fraction=1.5)


def test_small_sample_caps_review():
    run = ScreeningRun(
        "small", _run().candidates[:4],
        required_capabilities=("tool_use",),
        screened_capabilities=("tool_use",),
        pass_threshold=0.6)
    r = audit_run(run)
    assert r["verdict"] == "REVIEW"
    assert "small_sample" in r["flags"]


def test_no_candidates_review():
    r = audit_run(ScreeningRun("empty", []))
    assert r["verdict"] == "REVIEW"
    assert "no_candidates" in r["flags"]
    assert r["spearman"] is None


def test_decision_without_screen_score():
    cands = list(_run().candidates)
    cands[0] = CandidateRecord(
        "c00", screen_score=None, rollout_score=0.9,
        decision="advance")
    run = ScreeningRun(
        "x", cands, pass_threshold=0.6,
        required_capabilities=(),
        screened_capabilities=())
    r = audit_run(run)
    assert "decision_without_screen_score" in r["flags"]
    assert r["decisions_without_screen_score"] == ["c00"]
    assert r["verdict"] == "REVIEW"


def test_undocumented_inversion_flagged():
    cands = [
        CandidateRecord("a%d" % i, screen_score=0.9 - i * 0.05,
                        rollout_score=0.9 - i * 0.05,
                        decision="advance")
        for i in range(4)]
    cands.append(CandidateRecord(
        "low", screen_score=0.30, rollout_score=0.30,
        decision="advance"))
    cands += [
        CandidateRecord("r%d" % i, screen_score=0.5 - i * 0.05,
                        rollout_score=0.5 - i * 0.05,
                        decision="reject")
        for i in range(3)]
    run = ScreeningRun("x", cands, pass_threshold=0.6)
    r = audit_run(run)
    assert "undocumented_rank_inversion" in r["flags"]
    assert r["cutoff_margin"] < 0


def test_documented_override_not_flagged():
    cands = [
        CandidateRecord("a%d" % i, screen_score=0.9 - i * 0.05,
                        rollout_score=0.9 - i * 0.05,
                        decision="advance")
        for i in range(4)]
    cands.append(CandidateRecord(
        "low", screen_score=0.30, rollout_score=0.30,
        decision="advance",
        override_reason="safety review passed"))
    cands += [
        CandidateRecord("r%d" % i, screen_score=0.5 - i * 0.05,
                        rollout_score=0.5 - i * 0.05,
                        decision="reject")
        for i in range(3)]
    run = ScreeningRun("x", cands, pass_threshold=0.6)
    r = audit_run(run)
    assert "undocumented_rank_inversion" not in r["flags"]


def test_advance_below_capability_floor():
    cands = list(_run().candidates)
    cands[0] = CandidateRecord(
        "c00", screen_score=0.95, rollout_score=0.94,
        decision="advance",
        capability_scores={"tool_use": 0.95,
                           "planning": 0.95,
                           "recovery": 0.20})
    run = ScreeningRun(
        "x", cands, pass_threshold=0.6,
        required_capabilities=("tool_use", "planning",
                               "recovery"),
        screened_capabilities=("tool_use", "planning",
                               "recovery"),
        capability_floor=0.5)
    r = audit_run(run)
    assert r["advance_below_floor"] == ["c00"]
    assert "advance_below_capability_floor" in r["flags"]


def test_unevidenced_capability_flagged():
    cands = list(_run().candidates)
    cands[0] = CandidateRecord(
        "c00", screen_score=0.95, rollout_score=0.94,
        decision="advance",
        capability_scores={"tool_use": 0.95})
    run = ScreeningRun(
        "x", cands, pass_threshold=0.6,
        required_capabilities=("tool_use", "planning"),
        screened_capabilities=("tool_use", "planning"))
    r = audit_run(run)
    assert "c00" in r["unevidenced_candidates"]
    assert "unevidenced_capability" in r["flags"]


def test_blind_spot_without_rejects_reviews():
    cands = [c for c in _run().candidates
             if c.decision != "reject"]
    cands += [CandidateRecord(
        "h%d" % i, screen_score=0.4 - i * 0.05,
        rollout_score=0.4 - i * 0.05, decision="hold")
        for i in range(3)]
    run = ScreeningRun(
        "x", cands, pass_threshold=0.6,
        required_capabilities=("tool_use", "safety"),
        screened_capabilities=("tool_use",))
    r = audit_run(run)
    assert "blind_spot_capability" in r["flags"]
    assert "blind_spot_rejection" not in r["flags"]


def test_no_pass_threshold_flagged():
    run = ScreeningRun("x", _run().candidates)
    r = audit_run(run)
    assert "no_pass_threshold" in r["flags"]
    assert r["false_rejects"] == []


def test_compute_claim_unverifiable():
    run = ScreeningRun(
        "x", _run().candidates, pass_threshold=0.6,
        claimed_compute_saving=30.0)
    r = audit_run(run)
    assert "compute_claim_unverifiable" in r["flags"]
    assert r["measured_compute_saving"] is None


def test_tied_scores_spearman():
    cands = [
        CandidateRecord("c%d" % i, screen_score=0.5,
                        rollout_score=0.9 - i * 0.1,
                        decision="hold")
        for i in range(7)]
    r = audit_run(ScreeningRun("x", cands))
    # Constant screen scores carry no rank signal.
    assert r["spearman"] is None
    assert r["kendall_tau"] is None


def test_reference_arms_synthetic_and_shared_pool():
    assert all(r.synthetic for r in REFERENCE_RUNS)
    assert len(set(len(r.candidates)
                   for r in REFERENCE_RUNS)) == 1
    assert len(REFERENCE_RUNS) == 6
