"""Tests for the deletion regret receipt.

Reference scenarios are synthetic with round numbers; expected
values are computed by hand. Default row over 3 years: keep cost
36000, expected delete regret 10000, net delete 26000, break-even
need probability 0.36, net archive 30900, crossover 3600/85000.
"""

import pytest

from trustrun.deletion_regret_receipt import (
    DatasetRow,
    DeletionRegretRun,
    SummaryRow,
    audit_deletion_regret,
    audit_run,
    deletion_regret_breakdown,
    labeled_rows,
    reference_scenarios,
    summary,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_deletion_regret(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _dataset(**overrides):
    values = {"dataset_id": "ds-a", "storage_cost_per_year": 12000.0,
              "archive_cost_per_year": 1200.0,
              "need_probability": 0.10, "loss_if_needed": 100000.0,
              "restore_cost": 5000.0, "delay_loss": 10000.0,
              "future_value_assessed": True,
              "decision_maker": "joint",
              "proposed_action": "archive"}
    values.update(overrides)
    return DatasetRow(**values)


def _audit(datasets=None, claims=None, horizon=3.0):
    return audit_deletion_regret(DeletionRegretRun(
        datasets=[_dataset()] if datasets is None else datasets,
        horizon_years=horizon,
        summary=claims if claims is not None else SummaryRow()))


def test_clean_archive_ready():
    receipt = _receipt("clean_archive_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == [] and receipt.reviews == []


def test_default_arithmetic():
    entry = _receipt("clean_archive_ready").stats["datasets"][0]
    assert entry["keep_cost"] == 36000.0
    assert entry["expected_regret_delete"] == 10000.0
    assert entry["net_delete"] == 26000.0
    assert entry["annual_net_delete"] == pytest.approx(8666.6667)
    assert entry["break_even_need_probability"] == pytest.approx(0.36)
    assert entry["max_loss_delete_can_absorb"] == 360000.0
    assert entry["regret_ratio"] == pytest.approx(10000.0 / 36000.0)


def test_archive_arithmetic_and_crossover():
    entry = _receipt("clean_archive_ready").stats["datasets"][0]
    assert entry["archive_saving"] == 32400.0
    assert entry["expected_regret_archive"] == 1500.0
    assert entry["net_archive"] == 30900.0
    assert entry["archive_crossover_probability"] == \
        pytest.approx(3600.0 / 85000.0)
    assert entry["best_action_on_supplied_numbers"] == "archive"


def test_frontier_points():
    entry = _receipt("clean_archive_ready").stats["datasets"][0]
    frontier = dict((point["need_probability"], point["net_delete"])
                    for point in entry["frontier"])
    assert frontier[0.0] == 36000.0
    assert frontier[0.1] == 26000.0
    assert frontier[0.5] == -14000.0
    assert frontier[1.0] == -64000.0


def test_delete_negative_net_blocks():
    receipt = _receipt("delete_negative_net_block")
    assert receipt.verdict == "BLOCK"
    assert "delete_safe_negative_net" in _names(receipt.blocks)
    assert "proposed_delete_negative_net" in _names(receipt.blocks)


def test_delete_unmeasured_blocks_claim_reviews_proposal():
    receipt = _receipt("delete_unmeasured_block")
    assert "delete_safe_unmeasured" in _names(receipt.blocks)
    assert "proposed_delete_unmeasured" in _names(receipt.reviews)


def test_legal_hold_blocks():
    receipt = _receipt("legal_hold_delete_block")
    assert "delete_safe_legal_hold" in _names(receipt.blocks)
    assert "proposed_delete_legal_hold" in _names(receipt.blocks)


def test_retention_floor_blocks():
    receipt = _receipt("retention_floor_block")
    assert "delete_safe_below_retention_floor" in _names(receipt.blocks)


def test_age_at_floor_is_not_below():
    receipt = _audit([_dataset(age_years=5.0,
                               retention_floor_years=5.0,
                               proposed_action="delete")],
                     SummaryRow(claims_delete_safe=["ds-a"]))
    assert receipt.verdict == "READY"


def test_unassessed_blocks_claim():
    receipt = _receipt("unassessed_delete_block")
    assert "delete_safe_unassessed" in _names(receipt.blocks)


def test_silo_blocks_claim():
    receipt = _receipt("silo_decision_block")
    assert "delete_safe_silo_decision" in _names(receipt.blocks)


def test_silo_with_business_cosign_passes():
    receipt = _audit([_dataset(decision_maker="storage_admin",
                               co_signed_by_business=True,
                               proposed_action="delete")],
                     SummaryRow(claims_delete_safe=["ds-a"]))
    assert receipt.verdict == "READY"


def test_gross_claimed_as_net_named():
    receipt = _receipt("net_saving_gross_claimed_as_net_block")
    assert _names(receipt.blocks) == ["net_saving_gross_claimed_as_net"]


def test_true_annual_net_saving_claim_passes():
    receipt = _audit(claims=SummaryRow(
        claims_net_saving=[["ds-a", 26000.0 / 3.0]]))
    assert receipt.verdict == "READY"


def test_archive_annual_net_saving_claim():
    receipt = _audit(claims=SummaryRow(
        claims_net_saving=[{"dataset_id": "ds-a",
                            "annual_net_saving": 10300.0,
                            "action": "archive"}]))
    assert receipt.verdict == "READY"


def test_net_saving_mismatch_blocks():
    receipt = _audit(claims=SummaryRow(
        claims_net_saving=[["ds-a", 9000.0]]))
    assert "net_saving_mismatch" in _names(receipt.blocks)


def test_archive_better_contradicted():
    receipt = _receipt("archive_better_contradicted_block")
    names = _names(receipt.blocks)
    assert "archive_better_contradicted" in names
    assert "archive_better_negative_net" in names


def test_archive_better_unmeasured_without_restore_path():
    receipt = _audit([_dataset(restore_cost=None)],
                     SummaryRow(claims_archive_better=["ds-a"]))
    assert "archive_better_unmeasured" in _names(receipt.blocks)
    entry = receipt.stats["datasets"][0]
    assert entry["net_archive"] is None
    assert entry["archive_loss_if_needed"] is None


def test_archive_breaking_hold_blocks():
    receipt = _audit([_dataset(legal_hold=True,
                               archive_breaks_hold=True)],
                     SummaryRow(claims_archive_better=["ds-a"]))
    assert "archive_better_breaks_hold" in _names(receipt.blocks)


def test_archive_under_hold_without_breaking_passes():
    receipt = _audit([_dataset(legal_hold=True)],
                     SummaryRow(claims_archive_better=["ds-a"]))
    assert receipt.verdict == "READY"


def test_generic_headline_blocks():
    receipt = _receipt("generic_headline_block")
    assert _names(receipt.blocks) == ["generic_headline"]


def test_unknown_quantity_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=1.0, claimed_label="carbon_saved"))
    assert "headline_unknown_quantity" in _names(receipt.blocks)


def test_headline_mismatch_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=99999.0, claimed_label="total_net_delete"))
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_total_net_delete_passes():
    receipt = _audit(claims=SummaryRow(
        claimed_value=26000.0, claimed_label="total_net_delete"))
    assert receipt.verdict == "READY"


def test_unknown_dataset_blocks_by_name():
    receipt = _receipt("unknown_dataset_block")
    assert _names(receipt.blocks) == ["delete_safe_unknown_dataset"]


def test_proposed_negative_net_blocks_without_claim():
    receipt = _receipt("proposed_delete_negative_net_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["proposed_delete_negative_net"]


def test_unmeasured_review_without_claim():
    receipt = _receipt("unmeasured_review_no_claim")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []


def test_empty_case_review():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.stats["total_datasets"] == 0
    assert receipt.stats["total_net_delete"] is None


def test_regenerable_caps_loss():
    receipt = _receipt("regenerable_caps_loss_ready")
    entry = receipt.stats["datasets"][0]
    assert receipt.verdict == "READY"
    assert entry["effective_loss"] == 20000.0
    assert entry["loss_capped_by_regeneration"] is True
    assert entry["expected_regret_delete"] == 10000.0
    assert entry["net_delete"] == 26000.0


def test_regeneration_cost_without_regenerable_raises():
    with pytest.raises(ValueError):
        _dataset(regeneration_cost=1000.0)


def test_break_even_can_exceed_one():
    receipt = _audit([_dataset(loss_if_needed=10000.0,
                               proposed_action="delete")])
    entry = receipt.stats["datasets"][0]
    assert entry["break_even_need_probability"] == pytest.approx(3.6)


def test_zero_need_probability():
    receipt = _audit([_dataset(need_probability=0.0,
                               proposed_action="delete")],
                     SummaryRow(claims_delete_safe=["ds-a"]))
    entry = receipt.stats["datasets"][0]
    assert receipt.verdict == "READY"
    assert entry["expected_regret_delete"] == 0.0
    assert entry["max_loss_delete_can_absorb"] is None


def test_crossover_none_when_archive_loss_not_lower():
    receipt = _audit([_dataset(restore_cost=60000.0,
                               delay_loss=50000.0)])
    entry = receipt.stats["datasets"][0]
    assert entry["archive_crossover_probability"] is None


def test_totals_none_when_any_unmeasured():
    rows = [_dataset(),
            _dataset(dataset_id="ds-b", need_probability=None,
                     proposed_action="keep")]
    receipt = _audit(rows)
    assert receipt.stats["total_net_delete"] is None
    assert receipt.stats["total_net_delete_measured"] == 26000.0
    assert receipt.stats["measured_delete_count"] == 1
    assert receipt.stats["total_keep_cost"] == 72000.0


def test_headline_unmeasured_total_blocks():
    rows = [_dataset(),
            _dataset(dataset_id="ds-b", need_probability=None,
                     proposed_action="keep")]
    receipt = _audit(rows, SummaryRow(
        claimed_value=26000.0, claimed_label="total_net_delete"))
    assert "headline_unmeasured" in _names(receipt.blocks)


def test_archive_not_cheaper_reviews():
    receipt = _audit([_dataset(archive_cost_per_year=12000.0,
                               restore_cost=0.0, delay_loss=0.0)])
    assert "archive_not_cheaper" in _names(receipt.reviews)


def test_decision_maker_unstated_reviews():
    receipt = _audit([_dataset(decision_maker=None)])
    assert receipt.verdict == "REVIEW"
    assert "proposed_archive_decision_maker_unstated" in \
        _names(receipt.reviews)


def test_keep_proposal_no_structural_findings():
    receipt = _audit([_dataset(proposed_action="keep",
                               future_value_assessed=False,
                               decision_maker=None)])
    assert receipt.verdict == "READY"


def test_dict_input_and_aliases():
    receipt = audit_deletion_regret({
        "horizon_years": 3,
        "datasets": [{"id": "ds-a", "storage_cost": 12000,
                      "p_need": 0.1, "loss": 100000,
                      "assessed": True, "decision_maker": "joint",
                      "action": "delete"}],
        "claims_delete_safe": ["ds-a"]})
    assert receipt.verdict == "READY"
    assert receipt.stats["total_net_delete"] == 26000.0


def test_duplicate_dataset_id_raises():
    with pytest.raises(ValueError):
        DeletionRegretRun(datasets=[_dataset(), _dataset()])


def test_need_probability_out_of_range_raises():
    with pytest.raises(ValueError):
        _dataset(need_probability=1.5)


def test_negative_cost_raises():
    with pytest.raises(ValueError):
        _dataset(storage_cost_per_year=-1.0)


def test_bool_is_not_a_number():
    with pytest.raises(ValueError):
        _dataset(storage_cost_per_year=True)


def test_bad_proposed_action_raises():
    with pytest.raises(ValueError):
        _dataset(proposed_action="shred")


def test_malformed_claim_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_net_saving=[["ds-a"]])


def test_claimed_value_without_label_raises():
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=1.0)


def test_unknown_dataset_field_raises():
    with pytest.raises(ValueError):
        audit_deletion_regret({"datasets": [
            {"dataset_id": "x", "storage_cost_per_year": 1,
             "surprise": 2}]})


def test_horizon_scales_saving_not_regret():
    receipt = _audit(horizon=1.0)
    entry = receipt.stats["datasets"][0]
    assert entry["delete_saving"] == 12000.0
    assert entry["expected_regret_delete"] == 10000.0
    assert entry["net_delete"] == 2000.0
    assert entry["break_even_need_probability"] == \
        pytest.approx(0.12)


def test_breakdown_and_summary_and_alias():
    run = _run("clean_archive_ready")
    assert deletion_regret_breakdown(run)["total_net_archive"] == \
        30900.0
    receipt = audit_run(run)
    assert summary(receipt)["verdict"] == "READY"
    assert summary(receipt)["total_net_delete"] == 26000.0


def test_reference_scenarios_verdicts():
    verdicts = dict((run.name, audit_deletion_regret(run).verdict)
                    for run in reference_scenarios())
    assert len(verdicts) == 15
    assert verdicts["clean_archive_ready"] == "READY"
    assert verdicts["regenerable_caps_loss_ready"] == "READY"
    assert verdicts["empty_case_review"] == "REVIEW"
    assert verdicts["unmeasured_review_no_claim"] == "REVIEW"
    blocks = [name for name, verdict in verdicts.items()
              if verdict == "BLOCK"]
    assert len(blocks) == 11


def test_labeled_rows():
    rows = labeled_rows()
    assert len(rows) == 15
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "deletion_regret_receipt"
               for row in rows)
    first = rows[0]
    assert first["scenario"] == "clean_archive_ready"
    assert first["net_archive"] == 30900.0
    assert first["break_even_need_probability"] == pytest.approx(0.36)
