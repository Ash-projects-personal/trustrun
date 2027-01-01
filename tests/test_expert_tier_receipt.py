"""Tests for the expert tier receipt.

Reference scenarios are synthetic with round
numbers; expected values below are computed
by hand from those numbers. Most cases hold
a 12 GB model reading 2 GB per token on a
machine with 16 GB VRAM at 200 GB/s, 64 GB
RAM at 20 GB/s, and 512 GB NVMe at 5 GB/s,
hit shares 0.8/0.15/0.05, so tier ceilings
are 100/10/2.5 tok/s and the blended ceiling
is 1 / 0.043, about 23.2558 tok/s.
"""

import pytest

from trustrun.expert_tier_receipt import (
    ExpertTierRun,
    MachineRow,
    ModelRow,
    SetupRow,
    SummaryRow,
    audit_expert_tier,
    audit_run,
    expert_tier_breakdown,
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
    return audit_expert_tier(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _model(**overrides):
    values = {"model_id": "moe-a", "file_size_gb": 12.0,
        "active_gb_per_token": 2.0, "quant_bits": 4}
    values.update(overrides)
    return ModelRow(**values)


def _machine(**overrides):
    values = {"machine_id": "box-a",
        "vram_capacity_gb": 16.0, "ram_capacity_gb": 64.0,
        "nvme_capacity_gb": 512.0,
        "vram_bandwidth_gb_s": 200.0,
        "ram_bandwidth_gb_s": 20.0,
        "nvme_bandwidth_gb_s": 5.0}
    values.update(overrides)
    return MachineRow(**values)


def _setup(**overrides):
    values = {"model_id": "moe-a", "machine_id": "box-a",
        "vram_hit_share": 0.8, "ram_hit_share": 0.15,
        "nvme_hit_share": 0.05}
    values.update(overrides)
    return SetupRow(**values)


def _speed(tok_s=20.0, **overrides):
    claim = {"model_id": "moe-a", "machine_id": "box-a",
        "tok_s": tok_s, "quant_bits": 4,
        "context_tokens": 8192,
        "speculative_decoding": False}
    claim.update(overrides)
    return claim


def _custom(claims=None, models=None, machines=None,
        setups=None):
    return ExpertTierRun(name="custom",
        models=[_model()] if models is None else models,
        machines=[_machine()] if machines is None
            else machines,
        setups=[_setup()] if setups is None else setups,
        summary=SummaryRow() if claims is None else claims,
        synthetic=True)


def test_clean_tier_ready():
    receipt = _receipt("clean_tier_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []
    stats = receipt.stats
    assert stats["total_models"] == 1
    assert stats["total_machines"] == 1
    assert stats["total_setups"] == 1
    assert stats["spilling_setup_count"] == 0
    assert stats["unmeasured_setup_count"] == 0
    row = stats["setups"][0]
    assert row["bytes_read_per_token_gb"] == 2.0
    # Tier ceilings: bandwidth over 2 GB/token.
    assert row["vram_ceiling_tok_s"] == pytest.approx(100.0)
    assert row["ram_ceiling_tok_s"] == pytest.approx(10.0)
    assert row["nvme_ceiling_tok_s"] == pytest.approx(2.5)
    assert row["fastest_tier_ceiling_tok_s"] == \
        pytest.approx(100.0)
    # 2 * (0.8/200 + 0.15/20 + 0.05/5) = 0.043 s.
    assert row["time_per_token_s"] == pytest.approx(0.043)
    assert row["blended_ceiling_tok_s"] == \
        pytest.approx(1.0 / 0.043)
    assert row["fits_vram"] is True
    assert row["fits_ram"] is True
    assert row["fits_nvme"] is True
    assert row["fits_vram_plus_ram"] is True
    assert row["spill_gb_beyond_vram"] == 0.0
    assert row["spill_share_beyond_vram"] == 0.0
    assert row["hit_share_sum"] == pytest.approx(1.0)
    assert row["unaccounted_hit_share"] == pytest.approx(0.0)
    evaluation = stats["speed_claim_evaluations"][0]
    # Miss budget 5 / (2 * 20) = 0.125.
    assert evaluation["nvme_miss_budget_share"] == \
        pytest.approx(0.125)
    assert evaluation["required_residency_share"] == \
        pytest.approx(0.875)
    # Minimum NVMe bandwidth 20 * 2 * 0.05 = 2 GB/s;
    # all-NVMe would need 20 * 2 = 40 GB/s.
    assert evaluation["minimum_nvme_bandwidth_gb_s"] == \
        pytest.approx(2.0)
    assert evaluation[
        "minimum_nvme_bandwidth_all_nvme_gb_s"] == \
        pytest.approx(40.0)


def test_speed_exceeds_ceiling_block():
    receipt = _receipt("speed_exceeds_ceiling_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "speed_claim_exceeds_ceiling"]
    assert receipt.reviews == []
    evaluation = receipt.stats["speed_claim_evaluations"][0]
    # Miss budget 5 / (2 * 30); minimum NVMe
    # bandwidth 30 * 2 * 0.05 = 3 GB/s.
    assert evaluation["nvme_miss_budget_share"] == \
        pytest.approx(5.0 / 60.0)
    assert evaluation["minimum_nvme_bandwidth_gb_s"] == \
        pytest.approx(3.0)


def test_speed_unmeasured_no_hit_shares_block():
    receipt = _receipt(
        "speed_unmeasured_no_hit_shares_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "speed_claim_unmeasured"]
    assert _names(receipt.reviews) == ["hit_shares_missing"]
    row = receipt.stats["setups"][0]
    assert row["blended_ceiling_tok_s"] is None
    assert row["hit_share_sum"] is None
    assert row["unaccounted_hit_share"] is None
    # Tier ceilings are still measured.
    assert row["nvme_ceiling_tok_s"] == pytest.approx(2.5)
    evaluation = receipt.stats["speed_claim_evaluations"][0]
    assert evaluation["minimum_nvme_bandwidth_gb_s"] is None


def test_speed_conditions_missing_block():
    receipt = _receipt("speed_conditions_missing_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "speed_claim_conditions_missing"]
    assert "quant_bits" in receipt.blocks[0]
    assert "context_tokens" in receipt.blocks[0]
    assert "speculative_decoding" in receipt.blocks[0]


def test_fits_vram_spill_block():
    receipt = _receipt("fits_vram_spill_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "fits_claim_exceeds_capacity"]
    assert _names(receipt.reviews) == [
        "model_spills_beyond_vram"]
    row = receipt.stats["setups"][0]
    # 32 GB file, 16 GB VRAM: spill 16 GB, share 0.5.
    assert row["fits_vram"] is False
    assert row["fits_ram"] is True
    assert row["fits_vram_plus_ram"] is True
    assert row["spill_gb_beyond_vram"] == pytest.approx(16.0)
    assert row["spill_share_beyond_vram"] == pytest.approx(0.5)


def test_faster_than_contradicted_block():
    receipt = _receipt("faster_than_contradicted_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "faster_claim_contradicted"]
    assert receipt.reviews == []


def test_faster_than_unmeasured_block():
    receipt = _receipt("faster_than_unmeasured_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "faster_claim_unmeasured"]


def test_generic_headline_spilling_block():
    receipt = _receipt("generic_headline_spilling_block")
    assert receipt.verdict == "BLOCK"
    # The number matches the blended ceiling
    # exactly; the generic label still blocks
    # over a spilling setup.
    assert _names(receipt.blocks) == [
        "generic_headline_over_spilling_or_"
        "unmeasured_setup"]


def test_generic_headline_unmeasured_block():
    receipt = _receipt("generic_headline_unmeasured_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "generic_headline_over_spilling_or_"
        "unmeasured_setup",
        "headline_without_measurement"]


def test_spill_review_no_claim():
    receipt = _receipt("spill_review_no_claim")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert _names(receipt.reviews) == [
        "model_spills_beyond_vram"]
    assert receipt.stats["spilling_setup_count"] == 1


def test_empty_case_review_undefined_none():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "no_models_supplied", "no_machines_supplied",
        "no_setups_supplied"]
    stats = receipt.stats
    assert stats["setups"] == []
    assert stats["highest_blended_ceiling_tok_s"] is None
    assert stats["lowest_blended_ceiling_tok_s"] is None


def test_unknown_model_speed_block():
    receipt = _receipt("unknown_model_speed_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["speed_claim_unknown_id"]
    assert "'ghost'" in receipt.blocks[0]


def test_runs_on_storage_block():
    receipt = _receipt("runs_on_storage_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "runs_on_claim_exceeds_storage"]
    assert _names(receipt.reviews) == [
        "model_spills_beyond_vram",
        "model_spills_beyond_vram_plus_ram"]
    row = receipt.stats["setups"][0]
    assert row["fits_nvme"] is False
    # 600 GB file past 80 GB VRAM plus RAM.
    assert row["spill_gb_beyond_vram_plus_ram"] == \
        pytest.approx(520.0)


def test_measured_exceeds_ceiling_review():
    receipt = _receipt("measured_exceeds_ceiling_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "measured_speed_exceeds_ceiling"]
    row = receipt.stats["setups"][0]
    assert row["measured_tok_s"] == pytest.approx(30.0)
    assert row["measured_exceeds_ceiling"] is True


def test_hit_shares_unaccounted_review():
    receipt = _receipt("hit_shares_unaccounted_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "hit_shares_unaccounted"]
    row = receipt.stats["setups"][0]
    # Shares sum to 0.95; the blended ceiling is
    # unmeasured, never a partial one.
    assert row["hit_share_sum"] == pytest.approx(0.95)
    assert row["unaccounted_hit_share"] == pytest.approx(0.05)
    assert row["blended_ceiling_tok_s"] is None
    assert receipt.stats["unmeasured_setup_count"] == 1


def test_speed_partial_conditions_and_quant_mismatch():
    claim = _speed()
    del claim["context_tokens"]
    del claim["speculative_decoding"]
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claims_speed=[claim])))
    assert _names(receipt.blocks) == [
        "speed_claim_conditions_missing"]
    assert "quant_bits" not in receipt.blocks[0]
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(
            claims_speed=[_speed(quant_bits=8)])))
    assert _names(receipt.blocks) == [
        "speed_claim_quant_mismatch"]


def test_speed_exceeds_fastest_tier_stacks():
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claims_speed=[_speed(120.0)])))
    # 120 tok/s is above the 100 tok/s VRAM
    # ceiling and above the blended ceiling;
    # both named blocks stack.
    assert _names(receipt.blocks) == [
        "speed_claim_exceeds_fastest_tier_ceiling",
        "speed_claim_exceeds_ceiling"]


def test_speed_within_tolerance_ready():
    # Blended ceiling about 23.2558; one percent
    # tolerance reaches about 23.488.
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claims_speed=[_speed(23.4)])))
    assert receipt.verdict == "READY"
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claims_speed=[_speed(23.6)])))
    assert _names(receipt.blocks) == [
        "speed_claim_exceeds_ceiling"]


def test_speed_setup_missing_block():
    receipt = audit_expert_tier(_custom(
        machines=[_machine(),
            _machine(machine_id="box-b")],
        claims=SummaryRow(claims_speed=[
            _speed(machine_id="box-b")])))
    assert _names(receipt.blocks) == [
        "speed_claim_setup_missing"]


def test_speed_unmeasured_missing_bandwidth():
    receipt = audit_expert_tier(_custom(
        machines=[_machine(nvme_bandwidth_gb_s=None)],
        claims=SummaryRow(claims_speed=[_speed()])))
    assert _names(receipt.blocks) == [
        "speed_claim_unmeasured"]
    assert _names(receipt.reviews) == [
        "tier_bandwidth_missing"]
    row = receipt.stats["setups"][0]
    assert row["nvme_ceiling_tok_s"] is None
    assert row["blended_ceiling_tok_s"] is None


def test_zero_share_tier_needs_no_bandwidth():
    receipt = audit_expert_tier(_custom(
        machines=[_machine(ram_bandwidth_gb_s=None,
            nvme_bandwidth_gb_s=None)],
        setups=[_setup(vram_hit_share=1.0,
            ram_hit_share=0.0, nvme_hit_share=0.0)],
        claims=SummaryRow(claims_speed=[_speed(90.0)])))
    assert receipt.blocks == []
    row = receipt.stats["setups"][0]
    # All bytes from VRAM: 200 / 2 = 100 tok/s.
    assert row["blended_ceiling_tok_s"] == pytest.approx(100.0)


def test_active_bytes_missing_unmeasured():
    receipt = audit_expert_tier(_custom(
        models=[_model(active_gb_per_token=None)],
        claims=SummaryRow(claims_speed=[_speed()])))
    assert _names(receipt.blocks) == [
        "speed_claim_unmeasured"]
    assert _names(receipt.reviews) == [
        "active_bytes_missing"]
    row = receipt.stats["setups"][0]
    assert row["bytes_read_per_token_gb"] is None
    assert row["vram_ceiling_tok_s"] is None
    assert row["fastest_tier_ceiling_tok_s"] is None
    evaluation = receipt.stats["speed_claim_evaluations"][0]
    assert evaluation["nvme_miss_budget_share"] is None
    assert evaluation["required_residency_share"] is None
    assert evaluation[
        "minimum_nvme_bandwidth_all_nvme_gb_s"] is None


def test_miss_budget_arithmetic():
    # 7 GB/s NVMe, 8 GB read per token, claimed
    # 40 tok/s: miss budget 7 / (8 * 40) = 0.021875.
    receipt = audit_expert_tier(_custom(
        models=[_model(active_gb_per_token=8.0)],
        machines=[_machine(nvme_bandwidth_gb_s=7.0)],
        claims=SummaryRow(claims_speed=[_speed(40.0)])))
    evaluation = receipt.stats["speed_claim_evaluations"][0]
    assert evaluation["nvme_miss_budget_share"] == \
        pytest.approx(0.021875)
    assert evaluation["required_residency_share"] == \
        pytest.approx(0.978125)
    # Minimum NVMe bandwidth 40 * 8 * 0.05 = 16 GB/s.
    assert evaluation["minimum_nvme_bandwidth_gb_s"] == \
        pytest.approx(16.0)


def test_fits_claims_tiers_and_unmeasured():
    for tier in ("vram", "ram", "nvme", "vram_plus_ram",
            "VRAM"):
        receipt = audit_expert_tier(_custom(
            claims=SummaryRow(
                claims_fits=[["moe-a", "box-a", tier]])))
        assert receipt.blocks == [], tier
    receipt = audit_expert_tier(_custom(
        machines=[_machine(vram_capacity_gb=None)],
        claims=SummaryRow(
            claims_fits=[["moe-a", "box-a", "vram"]])))
    assert _names(receipt.blocks) == [
        "fits_claim_capacity_unmeasured"]
    assert receipt.stats["setups"][0]["fits_vram"] is None
    assert receipt.stats["setups"][0][
        "spill_share_beyond_vram"] is None
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(
            claims_fits=[["moe-a", "ghost", "vram"]])))
    assert _names(receipt.blocks) == ["fits_claim_unknown_id"]


def test_runs_on_unmeasured_and_unknown():
    receipt = audit_expert_tier(_custom(
        machines=[_machine(nvme_capacity_gb=None)],
        claims=SummaryRow(
            claims_runs_on=[["moe-a", "box-a"]])))
    assert _names(receipt.blocks) == [
        "runs_on_claim_storage_unmeasured"]
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(
            claims_runs_on=[["ghost", "box-a"]])))
    assert _names(receipt.blocks) == [
        "runs_on_claim_unknown_id"]


def test_faster_than_ready_and_setup_missing():
    models = [_model(), _model(model_id="moe-b")]
    setups = [_setup(measured_tok_s=12.0),
        _setup(model_id="moe-b", measured_tok_s=10.0)]
    receipt = audit_expert_tier(_custom(
        models=models, setups=setups,
        claims=SummaryRow(claims_faster_than=[
            ["moe-a", "box-a", "moe-b", "box-a"]])))
    assert receipt.verdict == "READY"
    receipt = audit_expert_tier(_custom(
        models=models, setups=[setups[0]],
        claims=SummaryRow(claims_faster_than=[
            ["moe-a", "box-a", "moe-b", "box-a"]])))
    assert _names(receipt.blocks) == [
        "faster_claim_setup_missing"]
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claims_faster_than=[
            ["moe-a", "box-a", "ghost", "box-a"]])))
    assert _names(receipt.blocks) == [
        "faster_claim_unknown_id"]


def test_claimed_label_quantities():
    for label, value in (("blended_ceiling_tok_s", 23.2558),
            ("vram_ceiling_tok_s", 100.0),
            ("ram_ceiling_tok_s", 10.0),
            ("nvme_ceiling_tok_s", 2.5),
            ("fastest_tier_ceiling_tok_s", 100.0),
            ("bytes_read_per_token_gb", 2.0),
            ("file_size_gb", 12.0),
            ("spill_share", 0.0),
            ("nvme_hit_share", 0.05)):
        receipt = audit_expert_tier(_custom(
            claims=SummaryRow(claimed_value=value,
                claimed_label=label)))
        assert receipt.blocks == [], label


def test_unrecognised_claim_label_blocks():
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claimed_value=20.0,
            claimed_label="vibes")))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "unrecognised_claim_label"]


def test_headline_without_measurement_block():
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claimed_value=20.0,
            claimed_label="measured_tok_s")))
    assert _names(receipt.blocks) == [
        "headline_without_measurement"]


def test_generic_headline_supported_and_mismatch():
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claimed_value=23.2558,
            claimed_label="overall")))
    assert receipt.verdict == "READY"
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claimed_value=20.0,
            claimed_label="overall")))
    assert _names(receipt.blocks) == [
        "claimed_value_mismatch"]


def test_claimed_value_without_label_promises_ceiling():
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claimed_value=20.0)))
    assert _names(receipt.blocks) == [
        "claimed_value_mismatch"]
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claimed_value=23.2558)))
    assert receipt.verdict == "READY"


def test_headline_named_setup_and_unspecified():
    models = [_model(), _model(model_id="moe-b")]
    setups = [_setup(), _setup(model_id="moe-b")]
    receipt = audit_expert_tier(_custom(
        models=models, setups=setups,
        claims=SummaryRow(claimed_value=23.2558,
            claimed_label="blended_ceiling_tok_s",
            claimed_model_id="moe-b",
            claimed_machine_id="box-a")))
    assert receipt.blocks == []
    receipt = audit_expert_tier(_custom(
        models=models, setups=setups,
        claims=SummaryRow(claimed_value=23.2558,
            claimed_label="blended_ceiling_tok_s")))
    assert _names(receipt.blocks) == [
        "headline_claim_setup_unspecified"]
    receipt = audit_expert_tier(_custom(
        claims=SummaryRow(claimed_value=23.2558,
            claimed_model_id="ghost",
            claimed_machine_id="box-a")))
    assert _names(receipt.blocks) == [
        "headline_claim_unknown_id"]
    receipt = audit_expert_tier(_custom(
        machines=[_machine(),
            _machine(machine_id="box-b")],
        claims=SummaryRow(claimed_value=23.2558,
            claimed_model_id="moe-a",
            claimed_machine_id="box-b")))
    assert _names(receipt.blocks) == [
        "headline_claim_setup_missing"]


def test_dict_input_with_aliases_and_flat_summary():
    receipt = audit_expert_tier({
        "name": "dict_case",
        "models": [{"id": "moe-a", "file_gb": 12.0,
            "bytes_per_token_gb": 2.0, "quant_bits": 4}],
        "machines": [{"id": "box-a", "vram_gb": 16.0,
            "ram_gb": 64.0, "nvme_gb": 512.0,
            "vram_bw_gb_s": 200.0, "ram_bw_gb_s": 20.0,
            "nvme_bw_gb_s": 5.0}],
        "setups": [{"model_id": "moe-a",
            "machine_id": "box-a", "vram_share": 0.8,
            "ram_share": 0.15, "nvme_share": 0.05}],
        "speed": [_speed()],
        "synthetic": True})
    assert receipt.verdict == "READY"
    assert receipt.stats["setups"][0][
        "blended_ceiling_tok_s"] == pytest.approx(1.0 / 0.043)


def test_bare_list_input_reviews():
    receipt = audit_run([_model()])
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "no_machines_supplied", "no_setups_supplied",
        "no_headline_presented"]


def test_claim_dict_forms_normalise():
    claims = SummaryRow(
        claims_speed={"model_id": "moe-a",
            "machine_id": "box-a",
            "tokens_per_second": 20.0},
        claims_fits={"model_id": "moe-a",
            "machine_id": "box-a", "tier": "VRAM"},
        claims_runs_on={"model_id": "moe-a",
            "machine_id": "box-a"},
        claims_faster_than={"model_id": "moe-a",
            "machine_id": "box-a",
            "comparator_model_id": "moe-b",
            "comparator_machine_id": "box-a"})
    assert claims.claims_speed[0]["tok_s"] == 20.0
    assert claims.claims_speed[0]["quant_bits"] is None
    assert claims.claims_fits == [{
        "model_id": "moe-a", "machine_id": "box-a",
        "tier": "vram"}]
    assert claims.claims_runs_on == [{
        "model_id": "moe-a", "machine_id": "box-a"}]
    assert claims.claims_faster_than[0][
        "other_model_id"] == "moe-b"


def test_alias_and_canonical_together_rejected():
    with pytest.raises(ValueError):
        audit_expert_tier({"models": [
            {"id": "a", "model_id": "a",
             "file_size_gb": 1.0}],
            "machines": [], "setups": []})
    with pytest.raises(ValueError):
        audit_expert_tier({
            "models": [], "machines": [], "setups": [],
            "summary": {"speed": [], "claims_speed": []}})


def test_flat_and_nested_summary_together_rejected():
    with pytest.raises(ValueError):
        audit_expert_tier({
            "models": [_model()], "machines": [_machine()],
            "setups": [_setup()],
            "summary": SummaryRow(),
            "claims_speed": [_speed()]})


def test_duplicate_ids_and_setup_rejected():
    with pytest.raises(ValueError):
        _custom(models=[_model(), _model()])
    with pytest.raises(ValueError):
        _custom(machines=[_machine(), _machine()])
    with pytest.raises(ValueError):
        _custom(setups=[_setup(), _setup()])


def test_setup_unknown_reference_raises():
    with pytest.raises(ValueError):
        _custom(setups=[_setup(model_id="ghost")])
    with pytest.raises(ValueError):
        _custom(setups=[_setup(machine_id="ghost")])


def test_model_validation_rejected():
    with pytest.raises(ValueError):
        _model(file_size_gb=0)
    with pytest.raises(ValueError):
        _model(file_size_gb=-1.0)
    with pytest.raises(ValueError):
        _model(file_size_gb=True)
    with pytest.raises(ValueError):
        _model(active_gb_per_token=0)
    with pytest.raises(ValueError):
        _model(total_params_billions=8.0,
            active_params_billions=66.0)
    with pytest.raises(ValueError):
        _model(experts_total=8, experts_active=64)
    with pytest.raises(ValueError):
        _model(quant_bits=0)
    with pytest.raises(ValueError):
        _model(quant_bits=65)
    with pytest.raises(ValueError):
        _model(quant_bits=4.0)


def test_machine_and_setup_validation_rejected():
    with pytest.raises(ValueError):
        _machine(vram_capacity_gb=-1.0)
    with pytest.raises(ValueError):
        _machine(nvme_bandwidth_gb_s=0)
    with pytest.raises(ValueError):
        _machine(ram_bandwidth_gb_s="fast")
    with pytest.raises(ValueError):
        _setup(vram_hit_share=1.5)
    with pytest.raises(ValueError):
        _setup(vram_hit_share=True)
    with pytest.raises(ValueError):
        # Shares sum to 1.05.
        _setup(nvme_hit_share=0.10)
    with pytest.raises(ValueError):
        _setup(measured_tok_s=0)


def test_zero_capacity_machine_is_supplied():
    receipt = audit_expert_tier(_custom(
        machines=[_machine(vram_capacity_gb=0.0)],
        claims=SummaryRow(
            claims_fits=[["moe-a", "box-a", "vram"]])))
    assert _names(receipt.blocks) == [
        "fits_claim_exceeds_capacity"]
    assert receipt.stats["setups"][0][
        "spill_share_beyond_vram"] == pytest.approx(1.0)


def test_claim_validation_rejected():
    with pytest.raises(ValueError):
        SummaryRow(claims_speed=[_speed(-1.0)])
    with pytest.raises(ValueError):
        SummaryRow(claims_speed=[
            _speed(context_tokens=0)])
    with pytest.raises(ValueError):
        SummaryRow(claims_speed=[
            _speed(speculative_decoding="yes")])
    with pytest.raises(ValueError):
        SummaryRow(claims_speed=[{"model_id": "moe-a",
            "machine_id": "box-a"}])
    with pytest.raises(ValueError):
        SummaryRow(claims_speed=[
            dict(_speed(), surprise=1)])
    with pytest.raises(ValueError):
        SummaryRow(claims_fits=[["moe-a", "box-a", "disk"]])
    with pytest.raises(ValueError):
        SummaryRow(claims_fits=[["moe-a", "box-a"]])
    with pytest.raises(ValueError):
        SummaryRow(claims_faster_than=[
            ["moe-a", "box-a", "moe-a", "box-a"]])
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=-1.0)
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=20.0,
            claimed_model_id="moe-a")


def test_rows_must_be_supplied():
    with pytest.raises(ValueError):
        ExpertTierRun()
    with pytest.raises(ValueError):
        audit_expert_tier({"name": "no_rows"})
    with pytest.raises(ValueError):
        audit_expert_tier(42)


def test_breakdown_keys():
    breakdown = expert_tier_breakdown(
        _run("fits_vram_spill_block"))
    assert breakdown["total_setups"] == 1
    assert breakdown["spilling_setup_count"] == 1
    assert breakdown["setups"][0][
        "spill_share_beyond_vram"] == pytest.approx(0.5)
    assert breakdown["speed_claim_evaluations"] == []


def test_summary_line_and_to_dict():
    receipt = _receipt("fits_vram_spill_block")
    text = summary(receipt)
    assert "fits_vram_spill_block: BLOCK" in text
    assert "spilling 1" in text
    payload = receipt.to_dict()
    assert payload["verdict"] == "BLOCK"
    assert payload["stats"]["quantity_bases"][
        "blended_ceiling_tok_s"]
    assert payload["prior_art"][0]["name"] == "Magnitude"
    assert receipt["name"] == "fits_vram_spill_block"


def test_name_override():
    receipt = audit_expert_tier(
        _run("clean_tier_ready"), name="renamed")
    assert receipt.name == "renamed"
    assert receipt.verdict == "READY"


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios())
    by_name = dict((row["scenario"], row) for row in rows)
    assert by_name["clean_tier_ready"]["verdict"] == "READY"
    assert by_name["fits_vram_spill_block"][
        "spill_share_beyond_vram"] == pytest.approx(0.5)
    assert by_name["empty_case_review"][
        "blended_ceiling_tok_s"] is None
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "expert_tier_receipt"
               for row in rows)


def test_every_scenario_verdict_pinned():
    expected = {
        "clean_tier_ready": "READY",
        "speed_exceeds_ceiling_block": "BLOCK",
        "speed_unmeasured_no_hit_shares_block": "BLOCK",
        "speed_conditions_missing_block": "BLOCK",
        "fits_vram_spill_block": "BLOCK",
        "faster_than_contradicted_block": "BLOCK",
        "faster_than_unmeasured_block": "BLOCK",
        "generic_headline_spilling_block": "BLOCK",
        "generic_headline_unmeasured_block": "BLOCK",
        "spill_review_no_claim": "REVIEW",
        "empty_case_review": "REVIEW",
        "unknown_model_speed_block": "BLOCK",
        "runs_on_storage_block": "BLOCK",
        "measured_exceeds_ceiling_review": "REVIEW",
        "hit_shares_unaccounted_review": "REVIEW",
    }
    actual = dict(
        (run.name, audit_expert_tier(run).verdict)
        for run in reference_scenarios())
    assert actual == expected
