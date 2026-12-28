"""Tests for the state-validity witness.

Reference arms are deterministic synthetic stub
arms with round counts, so every rate asserted
here can be checked by hand. They are not
measurements of any model or program.
"""

import pytest

from trustrun.state_validity_witness import (
    CASE_KINDS,
    DEFECTS,
    PRIOR_ART_REGISTRY,
    EquivalencePair,
    RetentionProbe,
    StateValidityRun,
    WitnessCase,
    audit_run,
    compare_runs,
    rank_by_witness,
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
        "clean_exact": "READY",
        "merged_history": "BLOCK",
        "retention_cap": "BLOCK",
        "fallback_bug": "BLOCK",
        "inflated_claim": "BLOCK",
        "hidden_only": "REVIEW",
        "small_pool": "REVIEW",
    }


def test_clean_exact_counts():
    receipt = _receipt("clean_exact")
    pooled = receipt["pooled"]
    assert receipt["blocks"] == []
    assert receipt["reviews"] == []
    assert pooled["hidden_pass_rate"] == pytest.approx(1.0)
    assert pooled["hidden_scored_cases"] == 20
    assert pooled["witness_correct_rate"] == (
        pytest.approx(1.0))
    assert pooled["witness_scored_cases"] == 40
    assert pooled["witness_wrong_cases"] == 0
    assert pooled["witness_mean_gap"] is None
    assert pooled["collision_rate"] == pytest.approx(0.0)
    assert pooled["omitted_history_rate"] == (
        pytest.approx(0.0))
    assert pooled["retention_loss_probe_rate"] == (
        pytest.approx(0.0))
    assert pooled["retention_mean_loss"] == (
        pytest.approx(0.0))
    assert pooled["fallback_wrong_rate"] == (
        pytest.approx(0.0))
    assert pooled["exact_branch_recovery_rate"] is None
    assert receipt["false_accept"] is False
    for family in ("family_a", "family_b"):
        entry = receipt["by_family"][family]
        assert entry["witness_scored_cases"] == 20
        assert entry["pairs"] == 10
        assert entry["retention_probes"] == 10


def test_merged_history_is_false_accept():
    receipt = _receipt("merged_history")
    pooled = receipt["pooled"]
    assert pooled["hidden_pass_rate"] == pytest.approx(1.0)
    assert pooled["witness_correct_rate"] == (
        pytest.approx(0.8))
    assert pooled["witness_wrong_cases"] == 8
    assert pooled["witness_mean_gap"] == pytest.approx(20.0)
    assert pooled["witness_max_gap"] == pytest.approx(20.0)
    assert receipt["false_accept"] is True
    assert len(receipt["false_accept_case_ids"]) == 8
    assert "family_a-witness-00" in (
        receipt["false_accept_case_ids"])
    assert any(
        "false accept" in b for b in receipt["blocks"])
    assert pooled["collision_rate"] == pytest.approx(0.4)
    assert pooled["collision_pairs"] == 8
    assert pooled["omitted_history_rate"] == (
        pytest.approx(0.4))
    assert receipt["defect_counts"]["representation"] == 8
    assert receipt["defect_counts"]["retention"] == 0


def test_retention_cap_loss_math():
    receipt = _receipt("retention_cap")
    pooled = receipt["pooled"]
    assert pooled["witness_correct_rate"] == (
        pytest.approx(0.75))
    assert pooled["witness_wrong_cases"] == 10
    assert pooled["witness_mean_gap"] == pytest.approx(10.0)
    assert pooled["retention_probes"] == 20
    assert pooled["retention_loss_probes"] == 12
    assert pooled["retention_loss_probe_rate"] == (
        pytest.approx(0.6))
    # 12 probes lose 10 each, 8 lose nothing.
    assert pooled["retention_mean_loss"] == (
        pytest.approx(6.0))
    assert pooled["retention_max_loss"] == (
        pytest.approx(10.0))
    assert pooled["retention_total_loss"] == (
        pytest.approx(120.0))
    assert receipt["defect_counts"]["retention"] == 10
    assert any(
        "pruning lowers" in b for b in receipt["blocks"])


def test_fallback_bug_exact_branch_recovers():
    receipt = _receipt("fallback_bug")
    pooled = receipt["pooled"]
    # Witness pool alone looks perfect; forcing the
    # fallback branch is what exposes the defect.
    assert pooled["witness_correct_rate"] == (
        pytest.approx(1.0))
    assert pooled["hidden_pass_rate"] == pytest.approx(1.0)
    assert pooled["fallback_scored_cases"] == 20
    assert pooled["fallback_wrong_cases"] == 8
    assert pooled["fallback_wrong_rate"] == (
        pytest.approx(0.4))
    assert pooled["fallback_mean_gap"] == pytest.approx(15.0)
    assert pooled["exact_branch_recorded_wrong_cases"] == 8
    assert pooled["exact_branch_recovered_cases"] == 8
    assert pooled["exact_branch_recovery_rate"] == (
        pytest.approx(1.0))
    assert receipt["false_accept"] is True
    assert "family_b-fallback-03" in (
        receipt["false_accept_case_ids"])
    assert receipt["defect_counts"]["fallback"] == 8
    assert any(
        "fallback_wrong_rate" in b
        for b in receipt["blocks"])


def test_inflated_claim_blocks_on_claims_not_false_accept():
    receipt = _receipt("inflated_claim")
    pooled = receipt["pooled"]
    assert pooled["hidden_pass_rate"] == pytest.approx(0.9)
    assert pooled["witness_correct_rate"] == (
        pytest.approx(0.9))
    assert pooled["witness_wrong_rate"] == (
        pytest.approx(0.1))
    assert receipt["false_accept"] is False
    assert receipt["pass_claim_inflation"] == (
        pytest.approx(0.09))
    assert receipt["wrong_claim_gap"] == pytest.approx(0.1)
    assert len(receipt["blocks"]) == 2
    assert any(
        "inflates witness correct rate" in b
        for b in receipt["blocks"])
    assert any(
        "understates witness wrong rate" in b
        for b in receipt["blocks"])


def test_hidden_only_never_ready():
    receipt = _receipt("hidden_only")
    assert receipt["verdict"] == "REVIEW"
    assert receipt["blocks"] == []
    assert receipt["hidden_pass_rate"] == pytest.approx(1.0)
    assert receipt["witness_correct_rate"] is None
    assert len(receipt["reviews"]) == 4
    assert any(
        "hidden pass alone cannot sign" in r
        for r in receipt["reviews"])
    assert any(
        "fallback untested" in r
        for r in receipt["reviews"])


def test_small_pool_below_minimum_witness():
    receipt = _receipt("small_pool")
    assert receipt["verdict"] == "REVIEW"
    assert receipt["blocks"] == []
    assert receipt["witness_correct_rate"] == (
        pytest.approx(1.0))
    assert len(receipt["reviews"]) == 1
    assert "below 20" in receipt["reviews"][0]


def test_one_wrong_witness_after_full_hidden_pass_blocks():
    # One proven wrong witness disproves exactness
    # even at a 1/40 wrong rate, far below the rate
    # bar, when the hidden suite passed in full.
    run = _arm("clean_exact")
    cases = []
    for case in run.cases:
        if case.case_id == "family_a-witness-00":
            case = WitnessCase(
                case.case_id, case.family, case.kind,
                100.0, program_value=99.0,
                branch="exact", defect="unlocalized")
        cases.append(case)
    receipt = audit_run(StateValidityRun(
        "one_wrong", cases, pairs=run.pairs,
        retention_probes=run.retention_probes))
    assert receipt["verdict"] == "BLOCK"
    assert receipt["witness_wrong_rate"] == (
        pytest.approx(0.025))
    assert receipt["false_accept_case_ids"] == (
        "family_a-witness-00",)
    assert receipt["defect_counts"]["unlocalized"] == 1


def test_wrong_witness_without_full_hidden_pass_reviews():
    run = _arm("inflated_claim")
    receipt = audit_run(StateValidityRun(
        "no_claims", run.cases, pairs=run.pairs,
        retention_probes=run.retention_probes))
    # Wrong rate 0.10 is not above the 0.10 block
    # bar, and the hidden suite did not pass in
    # full, so this caps at REVIEW.
    assert receipt["verdict"] == "REVIEW"
    assert receipt["blocks"] == []


def test_defect_counts_never_blended():
    receipt = _receipt("merged_history")
    assert set(receipt["defect_counts"]) == set(DEFECTS)
    assert sum(receipt["defect_counts"].values()) == 8
    assert "validity_score" not in receipt
    assert "overall_pass_rate" not in receipt
    pooled = receipt["pooled"]
    for field in ("hidden_pass_rate",
                  "witness_correct_rate",
                  "collision_rate",
                  "omitted_history_rate",
                  "retention_loss_probe_rate",
                  "fallback_wrong_rate"):
        assert field in pooled


def test_case_gap_and_correctness():
    correct = WitnessCase(
        "a", "f", "witness", 100.0, program_value=100.0)
    wrong = WitnessCase(
        "b", "f", "witness", 100.0, program_value=73.0,
        defect="transition")
    over = WitnessCase(
        "c", "f", "witness", 100.0, program_value=110.0)
    unscored = WitnessCase("d", "f", "witness", 100.0)
    assert correct.correct is True
    assert correct.gap == pytest.approx(0.0)
    assert wrong.wrong is True
    assert wrong.gap == pytest.approx(27.0)
    assert over.wrong is True
    assert over.gap == pytest.approx(-10.0)
    assert over.exceeds_oracle is True
    assert unscored.scored is False
    assert unscored.correct is None
    assert unscored.gap is None


def test_gap_mean_and_max_over_wrong_only():
    cases = [
        WitnessCase("h", "f", "hidden", 100.0,
                    program_value=100.0),
        WitnessCase("w0", "f", "witness", 100.0,
                    program_value=100.0),
        WitnessCase("w1", "f", "witness", 100.0,
                    program_value=90.0,
                    defect="representation"),
        WitnessCase("w2", "f", "witness", 100.0,
                    program_value=70.0,
                    defect="representation"),
        WitnessCase("w3", "f", "witness", 100.0),
    ]
    receipt = audit_run(StateValidityRun("gaps", cases))
    pooled = receipt["pooled"]
    assert pooled["witness_wrong_cases"] == 2
    assert pooled["witness_mean_gap"] == pytest.approx(20.0)
    assert pooled["witness_max_gap"] == pytest.approx(30.0)
    assert pooled["unscored_cases"] == 1


def test_pair_collision_and_omitted_definitions():
    collision = EquivalencePair("p0", "f", True, True, True)
    merged = EquivalencePair("p1", "f", True, True, False)
    omitted = EquivalencePair("p2", "f", False, True, False)
    safe_same = EquivalencePair("p3", "f", True, False, True)
    safe_diff = EquivalencePair("p4", "f", False, True, True)
    assert collision.collision is True
    assert collision.omitted is False
    assert merged.collision is True
    assert merged.omitted is True
    assert omitted.collision is False
    assert omitted.omitted is True
    assert safe_same.collision is False
    assert safe_diff.omitted is False


def test_omitted_denominators():
    run = _arm("merged_history")
    pooled = audit_run(run)["pooled"]
    # 8 omitted of 20 pairs; 14 pairs have differing
    # futures (8 merged plus 6 clean differing).
    assert pooled["omitted_history_rate"] == (
        pytest.approx(0.4))
    assert pooled["omitted_among_differing_rate"] == (
        pytest.approx(8.0 / 14.0))


def test_retention_probe_loss():
    probe = RetentionProbe("r", "f", 100.0, 85.0)
    assert probe.loss == pytest.approx(15.0)
    assert probe.has_loss is True
    flat = RetentionProbe("r2", "f", 100.0, 100.0)
    assert flat.loss == pytest.approx(0.0)
    assert flat.has_loss is False
    with pytest.raises(ValueError):
        RetentionProbe("r3", "f", 90.0, 100.0)


def test_exact_branch_recovery_partial_and_unrecorded():
    cases = [
        WitnessCase("h", "f", "hidden", 100.0,
                    program_value=90.0),
        WitnessCase("w", "f", "witness", 100.0,
                    program_value=100.0),
        WitnessCase("f0", "f", "fallback_forced", 100.0,
                    program_value=80.0, branch="fallback",
                    defect="fallback",
                    exact_branch_value=100.0),
        WitnessCase("f1", "f", "fallback_forced", 100.0,
                    program_value=80.0, branch="fallback",
                    defect="fallback",
                    exact_branch_value=80.0),
        WitnessCase("f2", "f", "fallback_forced", 100.0,
                    program_value=80.0, branch="fallback",
                    defect="unlocalized"),
    ]
    pooled = audit_run(
        StateValidityRun("rec", cases))["pooled"]
    assert pooled["fallback_wrong_cases"] == 3
    assert pooled["exact_branch_recorded_wrong_cases"] == 2
    assert pooled["exact_branch_recovered_cases"] == 1
    assert pooled["exact_branch_recovery_rate"] == (
        pytest.approx(0.5))


def test_unscored_share_caps_at_review():
    run = _arm("clean_exact")
    cases = list(run.cases)
    for i in range(20):
        cases.append(WitnessCase(
            "unscored-%02d" % i, "family_a", "witness",
            100.0))
    receipt = audit_run(StateValidityRun(
        "mixed", cases, pairs=run.pairs,
        retention_probes=run.retention_probes))
    assert receipt["unscored_cases"] == 20
    assert receipt["unscored_rate"] == pytest.approx(
        20.0 / 100.0)
    assert receipt["verdict"] == "REVIEW"
    assert receipt["blocks"] == []


def test_program_beating_oracle_flagged():
    run = _arm("clean_exact")
    cases = []
    for case in run.cases:
        if case.case_id == "family_a-witness-00":
            case = WitnessCase(
                case.case_id, case.family, case.kind,
                100.0, program_value=105.0, branch="exact")
        cases.append(case)
    receipt = audit_run(StateValidityRun(
        "over", cases, pairs=run.pairs,
        retention_probes=run.retention_probes))
    assert receipt["pooled"]["exceeds_oracle_cases"] == 1
    assert any(
        "beats the oracle" in r
        for r in receipt["reviews"])


def test_dict_inputs_accepted():
    run = StateValidityRun(
        "dicts",
        [{"case_id": "h", "family": "f", "kind": "hidden",
          "oracle_value": 100, "program_value": 100},
         {"case_id": "w", "family": "f", "kind": "witness",
          "oracle_value": 100, "program_value": 90,
          "branch": "exact", "defect": "transition"}],
        pairs=[{"pair_id": "p", "family": "f",
                "same_state_key": True,
                "futures_differ": True,
                "both_retained": False}],
        retention_probes=[
            {"probe_id": "r", "family": "f",
             "best_before_pruning": 100,
             "best_after_pruning": 95}])
    receipt = audit_run(run)
    assert receipt["verdict"] == "BLOCK"
    assert receipt["false_accept_case_ids"] == ("w",)
    assert receipt["collision_rate"] == pytest.approx(1.0)


def test_compare_same_pool_valid():
    result = compare_runs(
        [_arm("clean_exact"), _arm("merged_history")],
        baseline="clean_exact")
    assert result["valid"] is True
    delta = result["deltas"][1]["pooled_deltas"]
    assert delta["witness_correct_rate"] == (
        pytest.approx(-0.2))
    assert delta["collision_rate"] == pytest.approx(0.4)
    assert delta["hidden_pass_rate"] == pytest.approx(0.0)


def test_compare_different_pools_withholds_deltas():
    result = compare_runs(
        [_arm("clean_exact"), _arm("hidden_only")])
    assert result["valid"] is False
    assert result["deltas"] is None
    assert "withheld" in result["invalid_reason"]


def test_compare_unknown_baseline_raises():
    with pytest.raises(ValueError):
        compare_runs(
            [_arm("clean_exact")], baseline="missing")
    with pytest.raises(ValueError):
        compare_runs([])


def test_rank_by_witness_order():
    ranked = rank_by_witness()
    names = [r["name"] for r in ranked]
    # Witness rate decides: clean, fallback_bug, and
    # small_pool all sit at 1.0 with no collisions,
    # so name breaks the tie. Hidden-only has no
    # witness rate and ranks last despite its
    # perfect hidden pass.
    assert names == [
        "clean_exact",
        "fallback_bug",
        "small_pool",
        "inflated_claim",
        "merged_history",
        "retention_cap",
        "hidden_only",
    ]


def test_prior_art_registry_credits_diagnosis():
    arxiv = [e["arxiv"] for e in PRIOR_ART_REGISTRY]
    assert arxiv == ["2612.05893"]
    entry = PRIOR_ART_REGISTRY[0]
    assert entry["author"] == "Kaushik et al."
    assert entry["submitted"] == "2026-12-03"
    assert "15 of 15" in entry["finding"]
    assert "8 state defects" in entry["finding"]
    assert "5 " in entry["finding"]
    assert CASE_KINDS == (
        "hidden", "witness", "fallback_forced")


def test_validation():
    with pytest.raises(ValueError):
        WitnessCase("c", "f", "secret", 100.0)
    with pytest.raises(ValueError):
        WitnessCase("c", "f", "witness", 100.0,
                    branch="sideways")
    with pytest.raises(ValueError):
        WitnessCase("c", "f", "witness", 100.0,
                    defect="vibes")
    with pytest.raises(ValueError):
        WitnessCase("c", "f", "witness", True)
    with pytest.raises(ValueError):
        WitnessCase("c", "f", "witness", float("inf"))
    with pytest.raises(ValueError):
        WitnessCase("c", "f", "witness", 100.0,
                    program_value=float("nan"))
    with pytest.raises(ValueError):
        WitnessCase("", "f", "witness", 100.0)
    with pytest.raises(ValueError):
        EquivalencePair("p", "f", 1, True, True)
    with pytest.raises(ValueError):
        EquivalencePair("p", "f", True, "yes", True)
    with pytest.raises(ValueError):
        RetentionProbe("r", "f", 100.0, None)
    case = WitnessCase(
        "c", "f", "witness", 100.0, program_value=100.0)
    with pytest.raises(ValueError):
        StateValidityRun("dup", [case, case])
    with pytest.raises(ValueError):
        StateValidityRun(
            "dup2", [case],
            pairs=[EquivalencePair(
                "c", "f", True, False, True)])
    with pytest.raises(ValueError):
        StateValidityRun("empty", [])
    with pytest.raises(ValueError):
        StateValidityRun(
            "bad", [case], claimed_pass_rate=1.5)
    with pytest.raises(ValueError):
        StateValidityRun(
            "bad", [case], claimed_wrong_rate=-0.1)
    with pytest.raises(ValueError):
        StateValidityRun("bad", ["not-a-case"])
