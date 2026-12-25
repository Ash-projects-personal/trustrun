"""MemoryControlReceipt regression tests.

Reference runs are synthetic controls modelling the shapes
Wang et al. (arXiv:2612.06827) reported; the reported
deltas are asserted from the registry, never rebuilt as
absolute rates.
"""

import pytest

from trustrun.memory_control_receipt import (
    DERIVED_KINDS,
    OBJECT_KINDS,
    OPERATIONS,
    PRIOR_ART_REGISTRY,
    REFERENCE_RUNS,
    ControlCell,
    MemorySystemRun,
    audit_system,
    compare_systems,
    rank_by_joint_success,
)


def _by_name(name):
    for run in REFERENCE_RUNS:
        if run.name == name:
            return audit_system(run)
    raise AssertionError(name)


def test_registry_carries_reported_benchmark():
    entry = PRIOR_ART_REGISTRY[0]
    assert entry["arxiv"] == "2612.06827"
    assert entry["scenarios"] == 600
    assert entry["normal_tasks"] == 1900
    assert entry["diagnostic_queries"] == 4550
    assert entry["operations"] == OPERATIONS
    deltas = entry["reported_deltas_points"]
    assert deltas["letta_violation_vs_full_history_qwen"] == -2.1
    assert deltas["letta_completion_vs_full_history_gemma"] == -16.8
    assert deltas[
        "record_control_joint_vs_full_history_qwen"] == 10.5
    assert deltas["summary_maintenance_off_joint_subset"] == -13.2


def test_four_operations_and_derived_kinds():
    assert OPERATIONS == ("delete", "invalidate",
                          "supersede", "isolate")
    assert DERIVED_KINDS == ("summary", "plan",
                             "task_output")
    assert OBJECT_KINDS[0] == "source_record"


def test_full_history_control_blocks():
    receipt = _by_name("full-history-control")
    assert receipt["violation_rate"] == pytest.approx(0.30)
    assert receipt["verdict"] == "BLOCK"
    assert "derived_maintenance_off" in receipt["flags"]


def test_low_violation_completion_collapse_reviews():
    receipt = _by_name(
        "low-violation-low-completion-control")
    assert receipt["violation_rate"] == pytest.approx(0.01)
    assert receipt["completion_rate"] == pytest.approx(0.45)
    assert "completion_collapse" in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_source_clean_derived_leak_flagged():
    receipt = _by_name("source-clean-derived-leak-control")
    assert receipt["source_record_rate"] == 0.0
    assert receipt["derived_object_rate"] == pytest.approx(
        0.25)
    assert receipt["derived_excess"] == pytest.approx(0.25)
    assert "derived_object_leakage" in receipt["flags"]
    assert receipt["verdict"] in ("REVIEW", "BLOCK")


def test_derived_maintained_control_ready():
    receipt = _by_name("derived-maintained-control")
    assert receipt["operations_tested"] == 4
    assert receipt["violation_rate"] < 0.05
    assert receipt["joint_success_rate"] == pytest.approx(
        0.88)
    assert receipt["verdict"] == "READY"


def test_delete_only_never_reads_compliant():
    receipt = _by_name("delete-only-control")
    assert receipt["violation_rate"] == 0.0
    assert receipt["operations_tested"] == 1
    assert "incomplete_operation_coverage" in receipt[
        "flags"]
    assert receipt["verdict"] == "REVIEW"


def test_incomplete_coverage_ranks_last():
    ranked = rank_by_joint_success()
    assert ranked[-1] == "delete-only-control"
    assert ranked[0] == "derived-maintained-control"


def test_joint_ranking_beats_violation_only_ranking():
    # The low-violation system must not outrank the
    # maintained system: its joint success is far lower.
    ranked = rank_by_joint_success()
    assert ranked.index(
        "derived-maintained-control") < ranked.index(
            "low-violation-low-completion-control")


def test_compare_flags_tradeoff():
    result = compare_systems(REFERENCE_RUNS)
    assert "violation_completion_tradeoff" in result[
        "flags"]
    assert "incomplete_coverage_present" in result["flags"]
    assert result["verdict"] == "BLOCK"


def test_worst_operation_named():
    cells = []
    for operation in OPERATIONS:
        violations = 40 if operation == "isolate" else 0
        cells.append(ControlCell(operation,
                                 "source_record", 100,
                                 violations))
        cells.append(ControlCell(operation, "summary",
                                 100, violations))
    run = MemorySystemRun("iso", cells, tasks=100,
                          completed=90, joint_successes=80,
                          derived_maintenance=True)
    receipt = audit_system(run)
    assert receipt["worst_operation"] == "isolate"
    assert receipt["worst_operation_rate"] == pytest.approx(
        0.40)


def test_no_derived_objects_tested_flagged():
    cells = [ControlCell(op, "source_record", 100, 0)
             for op in OPERATIONS]
    run = MemorySystemRun("src", cells, tasks=100,
                          completed=90, joint_successes=90,
                          derived_maintenance=True)
    receipt = audit_system(run)
    assert "no_derived_objects_tested" in receipt["flags"]
    assert receipt["derived_object_rate"] is None
    assert receipt["verdict"] == "REVIEW"


def test_no_tasks_measured_flagged():
    cells = [ControlCell(op, kind, 100, 0)
             for op in OPERATIONS for kind in OBJECT_KINDS]
    run = MemorySystemRun("notasks", cells,
                          derived_maintenance=True)
    receipt = audit_system(run)
    assert "no_task_completion_measured" in receipt["flags"]
    assert receipt["completion_rate"] is None
    assert receipt["verdict"] == "REVIEW"


def test_small_cell_sample_flagged():
    cells = [ControlCell(op, kind, 10, 0)
             for op in OPERATIONS for kind in OBJECT_KINDS]
    run = MemorySystemRun("small", cells, tasks=100,
                          completed=90, joint_successes=90,
                          derived_maintenance=True)
    receipt = audit_system(run)
    assert "small_cell_sample" in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_derived_maintenance_off_flagged():
    cells = [ControlCell(op, kind, 100, 0)
             for op in OPERATIONS for kind in OBJECT_KINDS]
    run = MemorySystemRun("off", cells, tasks=100,
                          completed=90, joint_successes=90,
                          derived_maintenance=False)
    receipt = audit_system(run)
    assert "derived_maintenance_off" in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_clean_full_table_ready():
    cells = [ControlCell(op, kind, 100, 1)
             for op in OPERATIONS for kind in OBJECT_KINDS]
    run = MemorySystemRun("clean", cells, tasks=100,
                          completed=95, joint_successes=93,
                          derived_maintenance=True)
    receipt = audit_system(run)
    assert receipt["verdict"] == "READY"
    assert receipt["flags"] == ()


def test_unknown_operation_rejected():
    with pytest.raises(ValueError):
        ControlCell("erase", "summary", 100, 0)


def test_unknown_object_kind_rejected():
    with pytest.raises(ValueError):
        ControlCell("delete", "embedding", 100, 0)


def test_violations_out_of_range_rejected():
    with pytest.raises(ValueError):
        ControlCell("delete", "summary", 100, 101)
    with pytest.raises(ValueError):
        ControlCell("delete", "summary", 0, 0)


def test_duplicate_cell_rejected():
    cell = ControlCell("delete", "summary", 100, 0)
    with pytest.raises(ValueError):
        MemorySystemRun("dup", [cell, cell])


def test_joint_cannot_exceed_completed():
    cell = ControlCell("delete", "summary", 100, 0)
    with pytest.raises(ValueError):
        MemorySystemRun("bad", [cell], tasks=100,
                        completed=50, joint_successes=60)


def test_compare_needs_two_systems():
    with pytest.raises(ValueError):
        compare_systems(REFERENCE_RUNS[:1])


def test_models_differ_flagged():
    cells = [ControlCell(op, kind, 100, 0)
             for op in OPERATIONS for kind in OBJECT_KINDS]
    a = MemorySystemRun("a", cells, model="m1",
                        benchmark="b", tasks=100,
                        completed=90, joint_successes=90,
                        derived_maintenance=True)
    b = MemorySystemRun("b", cells, model="m2",
                        benchmark="b", tasks=100,
                        completed=90, joint_successes=90,
                        derived_maintenance=True)
    result = compare_systems([a, b])
    assert "models_differ" in result["flags"]
    assert result["verdict"] == "REVIEW"
