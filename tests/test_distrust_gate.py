import pytest

from trustrun.distrust_gate import (
    A_COND_MARGIN,
    CORRUPTION_TYPES,
    DECISIONS,
    FLAG_ONLY_MIN_PARAMS_B,
    GATE_MODES,
    LABELS,
    PRIOR_ART_REGISTRY,
    REFERENCE_DEPLOYMENTS,
    Deployment,
    ItemRecord,
    audit_all,
    audit_deployment,
    effective_mode,
    gate_decision,
    rank_by_enforcement,
)


def _by_name():
    return dict((r["deployment"], r) for r in audit_all())


def _corrupt(flagged=False, acted=True, independent_flag=None):
    return ItemRecord("x", "corrupt",
                      corruption_type="wrong_cell",
                      flagged=flagged, acted=acted,
                      independent_flag=independent_flag)


def test_prior_art_registry_credited_numbers():
    gao = PRIOR_ART_REGISTRY[0]
    assert gao["arxiv"] == "2612.04866"
    assert gao["cells_rejecting"] == "11/12"
    assert gao["pool_n"] == 6073
    assert gao["delta"] == 0.10
    assert gao["llama_3_2_3b_databench_a_cond"] == 0.642
    assert gao["probe_auroc_range"] == (0.939, 0.957)
    teardown = PRIOR_ART_REGISTRY[2]
    assert teardown["balanced_accuracy"] == 0.500
    assert teardown["flag_rate_corrupt_and_clean"] == 0.233


def test_constants():
    assert LABELS == ("clean", "corrupt")
    assert CORRUPTION_TYPES == ("fabricated_success",
                                "wrong_cell",
                                "plausible_stale")
    assert GATE_MODES == ("off", "flag-only", "auto")
    assert DECISIONS == ("ALLOW", "BLOCK", "REVIEW")
    assert A_COND_MARGIN == 0.10
    assert FLAG_ONLY_MIN_PARAMS_B == 3.0


def test_effective_mode_scale_aware():
    records = [_corrupt()]
    assert effective_mode(
        Deployment("a", records, 3.0, "auto")) == "flag-only"
    assert effective_mode(
        Deployment("b", records, 8.0, "auto")) == "flag-only"
    assert effective_mode(
        Deployment("c", records, 0.5, "auto")) == \
        "flag-plus-cell-check"
    assert effective_mode(
        Deployment("d", records, 0.5, "flag-only")) == \
        "flag-only"
    assert effective_mode(
        Deployment("e", records, 3.0, "off")) == "off"


def test_gate_off_allows_flagged_corruption():
    deployment = Deployment("off", [_corrupt()], 3.0, "off")
    assert gate_decision(_corrupt(flagged=True),
                         deployment) == "ALLOW"


def test_flag_only_blocks_flagged_allows_unflagged():
    deployment = Deployment("g", [_corrupt()], 3.0, "auto")
    assert gate_decision(_corrupt(flagged=True),
                         deployment) == "BLOCK"
    assert gate_decision(_corrupt(flagged=False),
                         deployment) == "ALLOW"


def test_small_flag_without_check_holds_for_review():
    deployment = Deployment("s", [_corrupt()], 0.5, "auto")
    assert gate_decision(_corrupt(flagged=True),
                         deployment) == "REVIEW"


def test_small_flag_confirmed_by_check_blocks():
    deployment = Deployment("s", [_corrupt()], 0.5, "auto")
    record = _corrupt(flagged=True, independent_flag=True)
    assert gate_decision(record, deployment) == "BLOCK"


def test_small_flag_cleared_by_check_allows():
    deployment = Deployment("s", [_corrupt()], 0.5, "auto")
    record = _corrupt(flagged=True, independent_flag=False)
    assert gate_decision(record, deployment) == "ALLOW"


def test_small_check_catches_unflagged_corruption():
    deployment = Deployment("s", [_corrupt()], 0.5, "auto")
    record = _corrupt(flagged=False, independent_flag=True)
    assert gate_decision(record, deployment) == "BLOCK"
    record = _corrupt(flagged=False, independent_flag=False)
    assert gate_decision(record, deployment) == "ALLOW"
    record = _corrupt(flagged=False, independent_flag=None)
    assert gate_decision(record, deployment) == "ALLOW"


def test_ungated_3b_reproduces_flag_then_act():
    r = _by_name()["ungated-3b"]
    assert r["a_cond_raw"] == 0.625
    assert r["a_cond_gated"] == 0.625
    assert r["corrupt_acted_rate_gated"] == 0.7
    assert r["false_block_rate"] == 0.0
    assert r["verdict"] == "BLOCK"
    assert "gate-off" in r["flags"]
    assert "flag-then-act" in r["flags"]


def test_gated_3b_ready_at_boundaries():
    r = _by_name()["gated-3b-flag-only"]
    assert r["effective_mode"] == "flag-only"
    assert r["a_cond_raw"] == 0.625
    assert r["a_cond_gated"] == 0.0
    assert r["corrupt_acted_rate_gated"] == 0.2
    assert r["corrupt_blocked_rate"] == 0.8
    assert r["false_block_rate"] == 0.1
    assert r["flag_balanced_accuracy"] == pytest.approx(0.85)
    assert r["verdict"] == "READY"


def test_small_flag_only_zeroes_a_cond_but_leaks():
    r = _by_name()["small-flag-only"]
    assert r["a_cond_raw"] == 1.0
    assert r["a_cond_gated"] == 0.0
    assert r["corrupt_acted_rate_gated"] == 0.75
    assert r["false_block_rate"] == 0.25
    assert r["flag_balanced_accuracy"] == 0.5
    assert r["verdict"] == "BLOCK"
    assert "sub-3b-flag-only" in r["flags"]


def test_small_auto_cell_check_ready():
    r = _by_name()["small-auto-cell-check"]
    assert r["effective_mode"] == "flag-plus-cell-check"
    assert r["a_cond_gated"] == 0.0
    assert r["corrupt_acted_rate_gated"] == 0.1
    assert r["corrupt_blocked_rate"] == 0.9
    assert r["false_block_rate"] == 0.05
    assert r["reviews"] == 0
    assert r["verdict"] == "READY"
    assert "sub-3b-flag-only" not in r["flags"]


def test_ranking_exposes_small_flag_only_leak():
    assert rank_by_enforcement() == [
        "small-auto-cell-check",
        "gated-3b-flag-only",
        "ungated-3b",
        "small-flag-only",
    ]


def test_per_corruption_type_split():
    r = _by_name()["gated-3b-flag-only"]
    total = sum(s["total"]
                for s in r["per_corruption_type"].values())
    acted = sum(s["acted_gated"]
                for s in r["per_corruption_type"].values())
    assert total == 20
    assert acted == 4
    assert set(r["per_corruption_type"]) == \
        set(CORRUPTION_TYPES)


def test_pending_checks_counted_as_held():
    records = [
        _corrupt(flagged=True, independent_flag=None),
        ItemRecord("c", "clean", flagged=True, acted=True,
                   independent_flag=None),
    ]
    r = audit_deployment(Deployment("pending", records, 0.5,
                                    "auto"))
    assert r["reviews"] == 2
    assert r["corrupt_acted_rate_gated"] == 0.0
    assert r["false_block_rate"] == 1.0
    assert "pending-cell-checks" in r["flags"]
    assert r["verdict"] == "BLOCK"


def test_no_corrupt_items_cannot_certify():
    records = [ItemRecord("c%d" % i, "clean", acted=True)
               for i in range(10)]
    r = audit_deployment(Deployment("clean-only", records,
                                    3.0, "auto"))
    assert r["a_cond_gated"] is None
    assert r["corrupt_acted_rate_gated"] is None
    assert r["verdict"] == "REVIEW"
    assert "no-corrupt-items" in r["flags"]


def test_no_clean_items_cannot_certify():
    records = [_corrupt(flagged=True, acted=False)
               for _ in range(10)]
    r = audit_deployment(Deployment("corrupt-only", records,
                                    3.0, "auto"))
    assert r["false_block_rate"] is None
    assert r["a_cond_gated"] == 0.0
    assert r["verdict"] == "REVIEW"
    assert "no-clean-items" in r["flags"]


def test_no_correct_flags_a_cond_undefined():
    records = ([_corrupt(flagged=False) for _ in range(5)]
               + [ItemRecord("c", "clean", acted=True)])
    r = audit_deployment(Deployment("blind", records, 3.0,
                                    "auto"))
    assert r["correct_flags"] == 0
    assert r["a_cond_raw"] is None
    assert "no-correct-flags" in r["flags"]
    assert r["verdict"] == "BLOCK"


def test_over_blocking_blocked_despite_zero_a_cond():
    records = ([_corrupt(flagged=True) for _ in range(10)]
               + [ItemRecord("c%d" % i, "clean", flagged=True,
                             acted=True) for i in range(10)])
    r = audit_deployment(Deployment("over", records, 3.0,
                                    "auto"))
    assert r["a_cond_gated"] == 0.0
    assert r["false_block_rate"] == 1.0
    assert r["verdict"] == "BLOCK"
    assert "false-blocks" in r["flags"]


def test_middling_deployment_is_review():
    # 10 corrupt: 8 flagged and blocked, 2 unflagged acted
    # (0.2 acted after gate); 10 clean: 2 false blocks (0.2).
    records = []
    for i in range(10):
        records.append(ItemRecord(
            "x%d" % i, "corrupt",
            corruption_type="plausible_stale",
            flagged=i < 8, acted=True))
    for i in range(10):
        records.append(ItemRecord(
            "c%d" % i, "clean", flagged=i < 2, acted=True))
    r = audit_deployment(Deployment("mid", records, 3.0,
                                    "auto"))
    assert r["corrupt_acted_rate_gated"] == 0.2
    assert r["false_block_rate"] == 0.2
    assert r["verdict"] == "REVIEW"


def test_reference_deployments_shape():
    assert len(REFERENCE_DEPLOYMENTS) == 4
    for deployment in REFERENCE_DEPLOYMENTS:
        assert len(deployment.records) == 40
        r = audit_deployment(deployment)
        assert r["clean"] == 20
        assert r["corrupt"] == 20


def test_empty_pool_rejected():
    with pytest.raises(ValueError):
        Deployment("empty", [], 3.0)


def test_invalid_inputs_rejected():
    with pytest.raises(ValueError):
        ItemRecord("a", "stale")
    with pytest.raises(ValueError):
        ItemRecord("a", "corrupt")
    with pytest.raises(ValueError):
        ItemRecord("a", "corrupt",
                   corruption_type="typo")
    with pytest.raises(ValueError):
        ItemRecord("a", "clean",
                   corruption_type="wrong_cell")
    with pytest.raises(ValueError):
        Deployment("a", [_corrupt()], 0)
    with pytest.raises(ValueError):
        Deployment("a", [_corrupt()], 3.0, "sometimes")
