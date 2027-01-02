"""Tests for the control lag receipt.

Reference scenarios are synthetic with round dates; expected
values are computed by hand. Default control: agreed
2026-01-01, live 2026-01-11, lag 10 days. Default KEV entry:
entered 2025-12-20, due 2026-01-21, after the live date, so
exposed days are 0. As-of date 2026-02-01 throughout.
"""

import pytest

from trustrun.control_lag_receipt import (
    ControlLagRun,
    ControlRow,
    KevRow,
    SummaryRow,
    audit_control_lag,
    audit_run,
    control_lag_breakdown,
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
    return audit_control_lag(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _control(**overrides):
    values = {"control_id": "mfa", "agreed_date": "2026-01-01",
              "live_date": "2026-01-11", "scope": "identity",
              "in_scope_kev_ids": None}
    values.update(overrides)
    return ControlRow(**values)


def _kev(**overrides):
    values = {"kev_id": "CVE-2026-0001",
              "catalog_entry_date": "2025-12-20",
              "due_date": "2026-01-21", "scope": "identity"}
    values.update(overrides)
    return KevRow(**values)


def _audit(controls=None, kev_rows=None, claims=None,
           as_of_date="2026-02-01"):
    return audit_control_lag(ControlLagRun(
        controls=[_control()] if controls is None else controls,
        kev_rows=[_kev()] if kev_rows is None else kev_rows,
        as_of_date=as_of_date,
        summary=claims if claims is not None else SummaryRow()))


def test_clean_live_ready():
    receipt = _receipt("clean_live_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == [] and receipt.reviews == []


def test_default_arithmetic():
    entry = _receipt("clean_live_ready").stats["controls"][0]
    assert entry["lag_days"] == 10
    assert entry["still_open_lag_days"] is None
    assert entry["is_live"] is True
    assert entry["exposed_kev_days"] == 0
    assert entry["kev_entered_during_lag_count"] == 0
    assert entry["kev_past_due_during_lag_count"] == 0
    assert entry["scope_basis"] == "all_supplied_kev_rows"


def test_default_case_stats():
    stats = _receipt("clean_live_ready").stats
    assert stats["total_controls"] == 1
    assert stats["live_count"] == 1
    assert stats["not_live_count"] == 0
    assert stats["live_share"] == 1.0
    assert stats["mean_completed_lag_days"] == 10.0
    assert stats["median_completed_lag_days"] == 10.0
    assert stats["max_completed_lag_days"] == 10
    assert stats["p90_completed_lag_days"] == 10
    assert stats["max_still_open_lag_days"] is None
    assert stats["total_exposed_kev_days"] == 0


def test_same_day_agreed_and_live_lag_zero():
    entry = _audit([_control(live_date="2026-01-01")],
                   kev_rows=[_kev(due_date="2025-12-25")]) \
        .stats["controls"][0]
    assert entry["lag_days"] == 0
    assert entry["exposed_kev_days"] == 0


def test_live_on_due_date_zero_exposed_ready():
    receipt = _receipt("live_on_due_date_ready")
    assert receipt.verdict == "READY"
    entry = receipt.stats["controls"][0]
    assert entry["exposed_kev_days"] == 0
    assert entry["kev_past_due_during_lag_count"] == 0


def test_live_one_day_after_due_one_exposed_day():
    entry = _audit(kev_rows=[_kev(
        catalog_entry_date="2026-01-01",
        due_date="2026-01-10")]).stats["controls"][0]
    assert entry["exposed_kev_days"] == 1
    assert entry["kev_past_due_during_lag_ids"] == \
        ["CVE-2026-0001"]


def test_kev_entered_on_agreed_date_counts_during_lag():
    entry = _receipt("live_on_due_date_ready") \
        .stats["controls"][0]
    assert entry["kev_entered_during_lag_count"] == 1


def test_kev_entered_on_live_date_not_during_lag():
    entry = _audit(kev_rows=[_kev(
        catalog_entry_date="2026-01-11",
        due_date="2026-01-14")]).stats["controls"][0]
    assert entry["kev_entered_during_lag_count"] == 0
    assert entry["exposed_kev_days"] == 0


def test_agreed_after_due_full_lag_exposed():
    receipt = _receipt("agreed_after_due_full_lag_exposed_block")
    entry = receipt.stats["controls"][0]
    assert entry["lag_days"] == 10
    assert entry["exposed_kev_days"] == 10
    names = _names(receipt.blocks)
    assert "protected_exposed_during_lag" in names
    assert "exposed_days_cap_exceeded" in names


def test_exposed_during_lag_arithmetic():
    receipt = _receipt("exposed_during_lag_protected_block")
    entry = receipt.stats["controls"][0]
    assert entry["lag_days"] == 30
    assert entry["exposed_kev_days"] == 20
    assert entry["kev_entered_during_lag_count"] == 1
    assert entry["kev_past_due_during_lag_count"] == 1
    assert receipt.stats["total_exposed_kev_days"] == 20
    names = _names(receipt.blocks)
    assert "protected_exposed_during_lag" in names
    assert "compliant_past_due_during_lag" in names
    assert "exposed_days_cap_exceeded" in names
    assert "max_lag_exceeded" not in names
    assert "exposed_kev_days_during_lag" in \
        _names(receipt.reviews)


def test_not_live_still_open_and_exposed_to_as_of():
    receipt = _receipt("not_live_past_due_block")
    entry = receipt.stats["controls"][0]
    assert entry["lag_days"] is None
    assert entry["still_open_lag_days"] == 31
    assert entry["exposed_kev_days"] == 22
    assert receipt.stats["max_still_open_lag_days"] == 31
    assert receipt.stats["mean_completed_lag_days"] is None
    assert receipt.stats["total_exposed_kev_days"] == 22
    assert receipt.stats[
        "total_exposed_kev_days_still_open_controls"] == 22
    assert receipt.stats[
        "total_exposed_kev_days_completed_controls"] is None


def test_not_live_past_due_blocks_stack():
    receipt = _receipt("not_live_past_due_block")
    names = _names(receipt.blocks)
    assert receipt.verdict == "BLOCK"
    assert "not_live_with_past_due_kev" in names
    assert "all_live_not_live" in names
    assert "protected_not_live" in names
    assert "protected_exposed_during_lag" in names
    assert "compliant_past_due_during_lag" in names
    assert "compliant_still_past_due_at_as_of" in names


def test_not_live_no_past_due_review_only():
    receipt = _receipt("not_live_no_past_due_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert _names(receipt.reviews) == ["control_not_live"]
    entry = receipt.stats["controls"][0]
    assert entry["still_open_lag_days"] == 31
    assert entry["exposed_kev_days"] == 0
    assert entry["kev_entered_during_lag_count"] == 1


def test_due_on_as_of_date_not_past_due_yet():
    receipt = _audit(
        controls=[_control(live_date=None)],
        kev_rows=[_kev(catalog_entry_date="2026-01-29",
                       due_date="2026-02-01")])
    assert "not_live_with_past_due_kev" not in \
        _names(receipt.blocks)
    assert receipt.stats["controls"][0]["exposed_kev_days"] == 0


def test_all_live_no_controls_blocks():
    receipt = _audit(controls=[],
                     claims=SummaryRow(claims_all_live=True))
    assert "all_live_no_controls" in _names(receipt.blocks)


def test_controls_live_alias_claim():
    receipt = _audit(
        controls=[_control(live_date=None)],
        kev_rows=[_kev(due_date="2026-03-01",
                       catalog_entry_date="2026-01-15")],
        claims=SummaryRow(claims_controls_live=True))
    assert "all_live_not_live" in _names(receipt.blocks)


def test_live_claim_unknown_and_not_live():
    receipt = _audit(
        controls=[_control(live_date=None)],
        kev_rows=[_kev(due_date="2026-03-01",
                       catalog_entry_date="2026-01-15")],
        claims=SummaryRow(claims_live=["mfa", "ghost"]))
    names = _names(receipt.blocks)
    assert "live_not_live" in names
    assert "live_unknown_control" in names


def test_protected_passes_when_live_before_due():
    receipt = _audit(claims=SummaryRow(claims_protected=["mfa"]))
    assert receipt.verdict == "READY"


def test_compliant_case_blocks_per_control():
    receipt = _audit(
        controls=[_control(),
                  _control(control_id="edr",
                           live_date="2026-01-31")],
        kev_rows=[_kev(catalog_entry_date="2026-01-05",
                       due_date="2026-01-11")],
        claims=SummaryRow(claims_case_compliant=True))
    names = _names(receipt.blocks)
    assert names.count("case_compliant_past_due_during_lag") == 1
    assert "edr" in receipt.blocks[0]


def test_case_compliant_no_controls_blocks():
    receipt = _audit(
        controls=[],
        claims=SummaryRow(claims_case_compliant=True))
    assert "case_compliant_no_controls" in _names(receipt.blocks)


def test_max_lag_exceeded_blocks_exact():
    receipt = _receipt("max_lag_exceeded_block")
    assert "max_lag_exceeded" in _names(receipt.blocks)


def test_max_lag_at_recomputed_passes():
    receipt = _audit(claims=SummaryRow(claims_max_lag_days=10))
    assert receipt.verdict == "READY"


def test_max_lag_still_open_already_exceeded():
    receipt = _audit(
        controls=[_control(live_date=None)],
        kev_rows=[_kev(catalog_entry_date="2026-01-15",
                       due_date="2026-03-01")],
        claims=SummaryRow(claims_max_lag_days=30))
    assert "max_lag_exceeded" in _names(receipt.blocks)


def test_max_lag_still_open_unmeasured_block():
    receipt = _receipt("still_open_max_lag_unmeasured_block")
    assert "max_lag_unmeasured" in _names(receipt.blocks)
    entry = receipt.stats["controls"][0]
    assert entry["still_open_lag_days"] == 7


def test_max_lag_no_controls_blocks():
    receipt = _audit(controls=[],
                     claims=SummaryRow(claims_max_lag_days=30))
    assert "max_lag_no_controls" in _names(receipt.blocks)


def test_exposed_cap_exceeded_one_day_over_blocks():
    receipt = _receipt("exposed_cap_exceeded_block")
    assert "exposed_days_cap_exceeded" in _names(receipt.blocks)
    assert receipt.stats["total_exposed_kev_days"] == 20


def test_exposed_cap_at_total_passes():
    receipt = _audit(
        controls=[_control(live_date="2026-01-31")],
        kev_rows=[_kev(catalog_entry_date="2026-01-05",
                       due_date="2026-01-11")],
        claims=SummaryRow(claims_exposed_days_cap=20))
    assert "exposed_days_cap_exceeded" not in \
        _names(receipt.blocks)


def test_no_exposed_claim_contradicted_and_unmeasured():
    receipt = _audit(
        controls=[_control(live_date="2026-01-31"),
                  _control(control_id="edr", agreed_date=None)],
        kev_rows=[_kev(catalog_entry_date="2026-01-05",
                       due_date="2026-01-11")],
        claims=SummaryRow(claims_no_exposed_kev_days=True))
    names = _names(receipt.blocks)
    assert "no_exposed_kev_days_contradicted" in names
    assert "no_exposed_kev_days_unmeasured" in names


def test_kev_no_exposed_contradicted():
    receipt = _audit(
        controls=[_control(live_date="2026-01-31")],
        kev_rows=[_kev(catalog_entry_date="2026-01-05",
                       due_date="2026-01-11")],
        claims=SummaryRow(
            claims_kev_no_exposed_days=["CVE-2026-0001"]))
    assert "kev_no_exposed_contradicted" in _names(receipt.blocks)
    assert "20" in receipt.blocks[-1]


def test_unknown_kev_blocks_by_name():
    receipt = _receipt("unknown_kev_block")
    assert "kev_no_exposed_unknown_kev" in _names(receipt.blocks)
    assert "CVE-9999-9999" in receipt.blocks[0]


def test_unknown_control_blocks_by_name():
    receipt = _receipt("unknown_control_block")
    assert "protected_unknown_control" in _names(receipt.blocks)
    assert "ghost" in receipt.blocks[0]


def test_generic_headline_blocks():
    receipt = _receipt("generic_headline_block")
    assert "generic_headline" in _names(receipt.blocks)


def test_generic_best_in_class_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=1, claimed_label="best-in-class"))
    assert "generic_headline" in _names(receipt.blocks)


def test_headline_unknown_quantity_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=1, claimed_label="patch_rate"))
    assert "headline_unknown_quantity" in _names(receipt.blocks)


def test_headline_mismatch_exact_day_count():
    receipt = _audit(claims=SummaryRow(
        claimed_value=11, claimed_label="max_completed_lag_days"))
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_mean_within_half_day_passes():
    receipt = _audit(claims=SummaryRow(
        claimed_value=10.4,
        claimed_label="mean_completed_lag_days"))
    assert receipt.verdict == "READY"


def test_headline_mean_beyond_half_day_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=10.6,
        claimed_label="mean_completed_lag_days"))
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_unmeasured_blocks():
    receipt = _audit(
        controls=[_control(agreed_date=None)],
        claims=SummaryRow(
            claimed_value=10,
            claimed_label="median_completed_lag_days"))
    assert "headline_unmeasured" in _names(receipt.blocks)


def test_unmeasured_agreed_blocks_stack():
    receipt = _receipt("unmeasured_agreed_block")
    names = _names(receipt.blocks)
    assert "protected_unmeasured" in names
    assert "max_lag_unmeasured" in names
    assert "exposed_days_cap_unmeasured" in names
    assert "agreed_date_unstated" in _names(receipt.reviews)
    entry = receipt.stats["controls"][0]
    assert entry["lag_days"] is None
    assert entry["exposed_kev_days"] is None


def test_aggregate_none_with_measured_subtotal():
    receipt = _audit(controls=[
        _control(),
        _control(control_id="edr", agreed_date=None)])
    stats = receipt.stats
    assert stats["total_exposed_kev_days"] is None
    assert stats["total_exposed_kev_days_measured"] == 0
    assert stats["max_completed_lag_days"] is None
    assert stats["max_completed_lag_days_measured"] == 10
    assert stats["mean_completed_lag_days"] is None
    assert stats["distinct_kev_past_due_count"] is None


def test_explicit_scope_list_narrows_kev_rows():
    receipt = _audit(
        controls=[_control(live_date="2026-01-31",
                           in_scope_kev_ids=["CVE-2026-0002"])],
        kev_rows=[_kev(catalog_entry_date="2026-01-05",
                       due_date="2026-01-11"),
                  _kev(kev_id="CVE-2026-0002",
                       catalog_entry_date="2026-01-05",
                       due_date="2026-03-01")],
        claims=SummaryRow(claims_protected=["mfa"]))
    entry = receipt.stats["controls"][0]
    assert entry["scope_basis"] == "explicit_list"
    assert entry["in_scope_kev_count"] == 1
    assert entry["exposed_kev_days"] == 0
    assert receipt.verdict == "READY"


def test_unknown_in_scope_kev_blocks_and_unmeasures():
    receipt = _audit(controls=[_control(
        in_scope_kev_ids=["CVE-2026-0001", "CVE-2026-9999"])])
    assert "in_scope_kev_unknown" in _names(receipt.blocks)
    entry = receipt.stats["controls"][0]
    assert entry["exposed_kev_days"] is None
    assert entry["exposed_kev_days_measured"] == 0
    assert receipt.stats["total_exposed_kev_days"] is None


def test_pair_totals_double_count_distinct_separate():
    receipt = _audit(
        controls=[_control(live_date="2026-01-31"),
                  _control(control_id="edr",
                           live_date="2026-01-31")],
        kev_rows=[_kev(catalog_entry_date="2026-01-05",
                       due_date="2026-01-11")])
    stats = receipt.stats
    assert stats["total_exposed_kev_days"] == 40
    assert stats["total_kev_past_due_during_lag_pairs"] == 2
    assert stats["total_kev_entered_during_lag_pairs"] == 2
    assert stats["distinct_kev_past_due_count"] == 1
    assert stats["controls_with_exposed_days_count"] == 2


def test_two_controls_median_mean_p90():
    receipt = _receipt("two_controls_median_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["mean_completed_lag_days"] == 15.0
    assert stats["median_completed_lag_days"] == 15.0
    assert stats["min_completed_lag_days"] == 10
    assert stats["max_completed_lag_days"] == 20
    assert stats["p90_completed_lag_days"] == 20
    assert stats["live_share"] == 1.0


def test_empty_case_review():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["empty_case"]
    assert receipt.stats["total_exposed_kev_days"] is None
    assert receipt.stats["live_share"] is None


def test_no_kev_rows_review_zero_on_supplied_basis():
    receipt = _audit(kev_rows=[])
    assert receipt.verdict == "REVIEW"
    assert "no_kev_rows_supplied" in _names(receipt.reviews)
    assert receipt.stats["total_exposed_kev_days"] == 0


def test_live_before_agreed_raises():
    with pytest.raises(ValueError):
        _control(agreed_date="2026-01-11",
                 live_date="2026-01-01")


def test_agreed_after_as_of_raises():
    with pytest.raises(ValueError):
        _audit([_control(agreed_date="2026-02-02",
                         live_date=None)])


def test_live_after_as_of_raises():
    with pytest.raises(ValueError):
        _audit([_control(live_date="2026-02-02")])


def test_kev_due_before_entry_raises():
    with pytest.raises(ValueError):
        _kev(catalog_entry_date="2026-01-11",
             due_date="2026-01-01")


def test_invalid_date_format_raises():
    with pytest.raises(ValueError):
        _control(agreed_date="01/01/2026")
    with pytest.raises(ValueError):
        _control(agreed_date="2026-02-30")
    with pytest.raises(ValueError):
        _kev(due_date="2026-1-21")


def test_missing_as_of_raises():
    with pytest.raises(ValueError):
        ControlLagRun(controls=[_control()], kev_rows=[_kev()])


def test_duplicate_control_id_raises():
    with pytest.raises(ValueError):
        ControlLagRun(controls=[_control(), _control()],
                      kev_rows=[_kev()], as_of_date="2026-02-01")


def test_duplicate_kev_id_raises():
    with pytest.raises(ValueError):
        ControlLagRun(controls=[_control()],
                      kev_rows=[_kev(), _kev()],
                      as_of_date="2026-02-01")


def test_duplicate_in_scope_ids_raise():
    with pytest.raises(ValueError):
        _control(in_scope_kev_ids=["CVE-2026-0001",
                                   "CVE-2026-0001"])


def test_malformed_claim_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_protected=[{"control_id": "mfa",
                                      "extra": 1}])
    with pytest.raises(ValueError):
        SummaryRow(claims_kev_no_exposed_days=[42])


def test_claimed_value_without_label_raises():
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=1)


def test_day_count_claim_must_be_integer():
    with pytest.raises(ValueError):
        SummaryRow(claims_max_lag_days=10.5)
    with pytest.raises(ValueError):
        SummaryRow(claims_exposed_days_cap=-1)
    with pytest.raises(ValueError):
        SummaryRow(claims_max_lag_days=True)


def test_dict_rows_and_aliases():
    receipt = audit_control_lag({
        "controls": [{"id": "mfa", "agreed": "2026-01-01",
                      "live": "2026-01-11"}],
        "kev": [{"cve_id": "CVE-2026-0001",
                 "date_added": "2025-12-20",
                 "due": "2026-01-21"}],
        "as_of": "2026-02-01",
        "claims_protected": ["mfa"]})
    assert receipt.verdict == "READY"
    assert receipt.stats["total_exposed_kev_days"] == 0


def test_unknown_dict_field_raises():
    with pytest.raises(ValueError):
        audit_control_lag({
            "controls": [{"control_id": "x", "bogus": 1}],
            "as_of_date": "2026-02-01"})


def test_row_to_dict_round_trip():
    control = _control(in_scope_kev_ids=["CVE-2026-0001"])
    assert ControlRow(**control.to_dict()).to_dict() == \
        control.to_dict()
    kev = _kev()
    assert KevRow(**kev.to_dict()).to_dict() == kev.to_dict()
    receipt = _receipt("clean_live_ready")
    as_dict = receipt.to_dict()
    assert as_dict["verdict"] == "READY"
    assert as_dict["stats"]["controls"][0]["lag_days"] == 10


def test_breakdown_and_summary_and_alias():
    run = _run("clean_live_ready")
    assert control_lag_breakdown(run)["total_controls"] == 1
    receipt = audit_run(run)
    result = summary(receipt)
    assert result["verdict"] == "READY"
    assert result["total_exposed_kev_days"] == 0
    assert result["median_completed_lag_days"] == 10.0


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios()) == 15
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "control_lag_receipt"
               for row in rows)
    assert all(row["date"] == "2027-01-01" for row in rows)
    verdicts = dict((row["scenario"], row["verdict"])
                    for row in rows)
    assert verdicts["clean_live_ready"] == "READY"
    assert verdicts["not_live_past_due_block"] == "BLOCK"
    assert verdicts["empty_case_review"] == "REVIEW"
    assert verdicts["not_live_no_past_due_review"] == "REVIEW"
