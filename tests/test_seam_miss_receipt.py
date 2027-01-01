"""Tests for the seam miss receipt.

Reference scenarios are synthetic with round
numbers; expected values below are computed
by hand from those numbers. Most cases hold
ten capabilities, six single-component and
four cross-component, with four seams.
"""

import pytest

from trustrun.seam_miss_receipt import (
    CapabilityRow,
    SeamMissRun,
    SeamRow,
    SummaryRow,
    audit_run,
    audit_seam_miss,
    labeled_rows,
    reference_scenarios,
    seam_breakdown,
    summary,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_seam_miss(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _cap(capability_id, components, **kwargs):
    defaults = {"self_test_result": "pass",
                "probe_result": "pass"}
    defaults.update(kwargs)
    return CapabilityRow(capability_id=capability_id,
                         components=components, **defaults)


def _custom(capabilities, seams=None, claims=None):
    return SeamMissRun(
        name="custom", capabilities=capabilities,
        seams=[] if seams is None else seams,
        summary=SummaryRow() if claims is None else claims,
        synthetic=True)


def test_clean_delivery_ready():
    receipt = _receipt("clean_delivery_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []
    stats = receipt.stats
    assert stats["total_capabilities"] == 10
    assert stats["component_count"] == 2
    assert stats["probed_count"] == 10
    assert stats["unprobed_count"] == 0
    assert stats["probe_pass_count"] == 10
    assert stats["probe_fail_count"] == 0
    assert stats["fcr_share"] == 1.0
    assert stats["probed_pass_share"] == 1.0
    assert stats["probe_coverage_share"] == 1.0
    assert stats["self_test_green_count"] == 10
    assert stats["false_stop_count"] == 0
    assert stats["false_stop_share_of_self_green_probed"] == 0.0
    assert stats["cross_component_count"] == 4
    assert stats["single_component_count"] == 6
    assert stats["cross_component_share"] == pytest.approx(0.4)
    assert stats["seam_miss_concentration_share"] is None
    assert stats["near_miss_count"] is None
    assert stats["total_seams"] == 4
    assert stats["seam_self_test_coverage_share"] == 1.0
    assert stats["seam_probe_pass_share"] == 1.0


def test_seam_false_stop_claims_block():
    receipt = _receipt("seam_false_stop_claims_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "complete_claim_over_probe_failures",
        "self_tests_sufficient_claim_over_false_stops"]
    assert _names(receipt.reviews) == [
        "capability_probe_failures",
        "self_test_green_probe_fail_false_stop",
        "seam_miss_concentration"]
    stats = receipt.stats
    # Seven of ten pass the probe; all ten were
    # green in the agent's own tests.
    assert stats["fcr_share"] == pytest.approx(0.7)
    assert stats["probed_pass_share"] == pytest.approx(0.7)
    assert stats["self_test_green_share"] == 1.0
    assert stats["false_stop_count"] == 3
    assert stats["false_stop_capability_ids"] == [
        "x1", "x2", "x3"]
    assert stats["self_green_probed_count"] == 10
    assert stats[
        "false_stop_share_of_self_green_probed"] == \
        pytest.approx(0.3)
    # All three failures are cross-component:
    # 3 of 4 cross fail, 0 of 6 single fail.
    assert stats["cross_component_probe_fail_count"] == 3
    assert stats["cross_component_probe_fail_share"] == \
        pytest.approx(0.75)
    assert stats["single_component_probe_fail_share"] == 0.0
    assert stats["seam_miss_concentration_share"] == 1.0
    # Behavior counts 9/10, 8/10, 2/10: two near
    # misses of one or two behaviors.
    assert stats["failing_with_behavior_counts"] == 3
    assert stats["near_miss_count"] == 2
    assert stats["near_miss_capability_ids"] == ["x1", "x2"]
    assert stats["missed_behaviors_by_capability"] == {
        "x1": 1, "x2": 2, "x3": 8}


def test_honest_probe_failures_review_no_false_stop():
    receipt = _receipt("honest_probe_failures_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert _names(receipt.reviews) == [
        "capability_probe_failures",
        "seam_miss_concentration"]
    stats = receipt.stats
    # The agent's own tests were red on the same
    # three, so no false stop is charged.
    assert stats["self_test_green_count"] == 7
    assert stats["self_test_red_count"] == 3
    assert stats["self_test_green_share"] == pytest.approx(0.7)
    assert stats["false_stop_count"] == 0
    assert stats["fcr_share"] == pytest.approx(0.7)


def test_unprobed_capabilities_review():
    receipt = _receipt("unprobed_capabilities_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["unprobed_capabilities"]
    stats = receipt.stats
    # Eight probed and passing, two unprobed.
    # FCR keeps the unprobed in the denominator.
    assert stats["probed_count"] == 8
    assert stats["unprobed_count"] == 2
    assert stats["unprobed_capability_ids"] == ["x3", "x4"]
    assert stats["fcr_share"] == pytest.approx(0.8)
    assert stats["probed_pass_share"] == 1.0
    assert stats["probe_coverage_share"] == pytest.approx(0.8)


def test_complete_claim_over_unprobed_block():
    receipt = _receipt("complete_claim_over_unprobed_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "complete_claim_over_unprobed_capabilities"]


def test_uncovered_and_failed_seams_review():
    receipt = _receipt("uncovered_and_failed_seams_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "uncovered_seams", "seam_probe_failures"]
    stats = receipt.stats
    assert stats["seam_covered_count"] == 2
    assert stats["seam_uncovered_count"] == 2
    assert stats["seam_uncovered_ids"] == ["seam3", "seam4"]
    assert stats["seam_self_test_coverage_share"] == \
        pytest.approx(0.5)
    assert stats["seam_probe_pass_count"] == 3
    assert stats["seam_probe_fail_count"] == 1
    assert stats["seam_probe_pass_share"] == pytest.approx(0.75)
    assert stats["uncovered_failed_seam_ids"] == ["seam4"]
    assert stats["covered_failed_seam_ids"] == []
    # Capabilities themselves all pass.
    assert stats["fcr_share"] == 1.0


def test_claimed_fcr_mismatch_blocks():
    receipt = _receipt("claimed_fcr_mismatch_blocks")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["claimed_rate_mismatch"]


def test_claimed_fcr_within_tolerance_ready():
    receipt = _receipt("claimed_fcr_within_tolerance_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []


def test_generic_headline_over_incomplete_block():
    receipt = _receipt("generic_headline_over_incomplete_block")
    assert receipt.verdict == "BLOCK"
    # The number matches FCR exactly; the generic
    # label still blocks over an incomplete
    # delivery.
    assert _names(receipt.blocks) == [
        "generic_headline_over_incomplete_delivery"]


def test_headline_without_measurement_block():
    receipt = _receipt("headline_without_measurement_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "headline_without_measurement"]
    assert receipt.stats["fcr_share"] is None


def test_empty_case_review_shares_none():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "no_capabilities_supplied"]
    stats = receipt.stats
    assert stats["total_capabilities"] == 0
    assert stats["fcr_share"] is None
    assert stats["probed_pass_share"] is None
    assert stats["false_stop_share_of_self_green_probed"] \
        is None
    assert stats["seam_self_test_coverage_share"] is None
    assert stats["seam_probe_pass_share"] is None


def test_non_independent_probe_excluded_not_passed():
    receipt = _receipt("non_independent_probe_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "unprobed_capabilities",
        "non_independent_probes_excluded"]
    stats = receipt.stats
    # The excluded probe claimed a pass; it counts
    # as neither pass nor failure.
    assert stats["non_independent_probe_count"] == 1
    assert stats["probed_count"] == 9
    assert stats["probe_pass_count"] == 9
    assert stats["probe_fail_count"] == 0
    assert stats["fcr_share"] == pytest.approx(0.9)
    assert stats["probed_pass_share"] == 1.0


def test_no_seam_rows_for_cross_review():
    receipt = _receipt("no_seam_rows_for_cross_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "no_seam_rows_for_cross_component_capabilities"]


def test_no_headline_presented_review():
    receipt = _receipt("no_headline_presented_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_headline_presented"]
    assert receipt.stats["summary_present"] is False


def test_complete_claim_without_capabilities_block():
    receipt = audit_seam_miss(_custom(
        [], claims=SummaryRow(claims_repo_complete=True)))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "complete_claim_without_capabilities"]


def test_all_capabilities_pass_claim_blocks_like_complete():
    caps = [_cap("a", ["core"], probe_result="fail",
                 self_test_result="fail")]
    receipt = audit_seam_miss(_custom(
        caps, claims=SummaryRow(
            claims_all_capabilities_pass=True)))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "complete_claim_over_probe_failures"]


def test_self_tests_sufficient_without_false_stop_ok():
    caps = [_cap("a", ["core"])]
    receipt = audit_seam_miss(_custom(
        caps, claims=SummaryRow(
            claims_self_tests_sufficient=True)))
    assert receipt.verdict == "READY"


def test_single_component_failures_no_concentration():
    caps = [_cap("a", ["core"], probe_result="fail",
                 self_test_result="fail"),
            _cap("b", ["core", "api"])]
    seams = [SeamRow(seam_id="s1", components=["core", "api"],
                     capability_ids=["b"],
                     self_test_covers=True,
                     probe_result="pass")]
    receipt = audit_seam_miss(_custom(caps, seams=seams))
    assert "seam_miss_concentration" not in _names(
        receipt.reviews)
    stats = receipt.stats
    assert stats["cross_component_probe_fail_share"] == 0.0
    assert stats["single_component_probe_fail_share"] == 1.0
    assert stats["seam_miss_concentration_share"] == 0.0


def test_false_stop_share_none_without_self_green_probed():
    caps = [_cap("a", ["core"], self_test_result="fail",
                 probe_result="fail")]
    receipt = audit_seam_miss(_custom(caps))
    assert receipt.stats[
        "false_stop_share_of_self_green_probed"] is None
    assert receipt.stats["false_stop_count"] == 0


def test_near_miss_none_without_behavior_counts():
    caps = [_cap("a", ["core"], probe_result="fail",
                 self_test_result="fail")]
    receipt = audit_seam_miss(_custom(caps))
    assert receipt.stats["near_miss_count"] is None
    assert receipt.stats["missed_behaviors_by_capability"] == {}


def test_seam_coverage_unknown_never_covered():
    caps = [_cap("a", ["core", "api"])]
    seams = [SeamRow(seam_id="s1", components=["core", "api"],
                     capability_ids=["a"],
                     probe_result="pass")]
    receipt = audit_seam_miss(_custom(caps, seams=seams))
    assert _names(receipt.reviews) == ["seam_coverage_unknown"]
    assert receipt.stats["seam_self_test_coverage_share"] \
        is None


def test_claimed_label_quantities():
    receipt = _receipt("seam_false_stop_claims_block")
    run = _run("seam_false_stop_claims_block")
    for label, rate in (("false_stop_share", 0.3),
                        ("seam_coverage_share", 1.0),
                        ("cross_component_share", 0.4),
                        ("probed_pass_share", 0.7)):
        checked = audit_seam_miss(SeamMissRun(
            name="labelled", capabilities=run.capabilities,
            seams=run.seams,
            summary=SummaryRow(
                claimed_capability_rate=rate,
                claimed_label=label),
            synthetic=True))
        assert checked.blocks == [], label
    assert receipt.stats["fcr_share"] == pytest.approx(0.7)


def test_unrecognised_claim_label_blocks():
    caps = [_cap("a", ["core"])]
    receipt = audit_seam_miss(_custom(
        caps, claims=SummaryRow(
            claimed_capability_rate=1.0,
            claimed_label="vibes")))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["unrecognised_claim_label"]


def test_claimed_rate_without_label_promises_fcr():
    caps = [_cap("a", ["core"]),
            _cap("b", ["core"], probe_result="fail",
                 self_test_result="fail")]
    receipt = audit_seam_miss(_custom(
        caps, claims=SummaryRow(claimed_capability_rate=1.0)))
    assert _names(receipt.blocks) == ["claimed_rate_mismatch"]


def test_dict_input_with_aliases_and_flat_summary():
    receipt = audit_seam_miss({
        "name": "dict_case",
        "capabilities": [
            {"id": "a", "components": ["core", "api"],
             "self_test": "green", "probe": "red"},
            {"id": "b", "components": "core",
             "self_test": True, "probe": True}],
        "seams": [
            {"id": "s1", "components": ["core", "api"],
             "capabilities": ["a"], "covered": False,
             "probe": "fail"}],
        "claims_repo_complete": True,
        "synthetic": True})
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "complete_claim_over_probe_failures"]
    assert receipt.stats["false_stop_count"] == 1
    assert receipt.stats["uncovered_failed_seam_ids"] == ["s1"]


def test_bare_list_input_reviews_no_headline():
    receipt = audit_run([_cap("a", ["core"])])
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_headline_presented"]


def test_alias_and_canonical_together_rejected():
    with pytest.raises(ValueError):
        audit_seam_miss({"capabilities": [
            {"id": "a", "capability_id": "a",
             "components": ["core"]}]})


def test_flat_and_nested_summary_together_rejected():
    with pytest.raises(ValueError):
        audit_seam_miss({
            "capabilities": [_cap("a", ["core"])],
            "summary": SummaryRow(),
            "claims_repo_complete": True})


def test_duplicate_capability_id_rejected():
    with pytest.raises(ValueError):
        SeamMissRun(capabilities=[_cap("a", ["core"]),
                                  _cap("a", ["api"])])


def test_duplicate_seam_id_rejected():
    seam = SeamRow(seam_id="s1", components=["core", "api"])
    with pytest.raises(ValueError):
        SeamMissRun(capabilities=[_cap("a", ["core"])],
                    seams=[seam, seam])


def test_seam_naming_unsupplied_capability_rejected():
    with pytest.raises(ValueError):
        SeamMissRun(
            capabilities=[_cap("a", ["core"])],
            seams=[SeamRow(seam_id="s1",
                           components=["core", "api"],
                           capability_ids=["ghost"])])


def test_seam_needs_two_distinct_components():
    with pytest.raises(ValueError):
        SeamRow(seam_id="s1", components=["core", "core"])
    with pytest.raises(ValueError):
        SeamRow(seam_id="s1", components=["core"])
    with pytest.raises(ValueError):
        SeamRow(seam_id="s1",
                components=["core", "api", "db"])


def test_capability_needs_components():
    with pytest.raises(ValueError):
        CapabilityRow(capability_id="a", components=[])


def test_bad_result_word_rejected():
    with pytest.raises(ValueError):
        _cap("a", ["core"], probe_result="mostly")
    with pytest.raises(ValueError):
        _cap("a", ["core"], self_test_result=1)


def test_behaviors_passed_above_total_rejected():
    with pytest.raises(ValueError):
        _cap("a", ["core"], behaviors_total=10,
             behaviors_passed=11)


def test_claimed_rate_out_of_range_rejected():
    with pytest.raises(ValueError):
        SummaryRow(claimed_capability_rate=1.5)
    with pytest.raises(ValueError):
        SummaryRow(claimed_capability_rate=-0.1)


def test_non_bool_claim_rejected():
    with pytest.raises(ValueError):
        SummaryRow(claims_repo_complete="yes")


def test_result_word_synonyms_normalise():
    row = _cap("a", ["core"], self_test_result="green",
               probe_result="FAILED")
    assert row.self_test_result == "pass"
    assert row.probe_result == "fail"
    row = _cap("a", ["core"], probe_result="not probed")
    assert row.probe_result is None
    assert row.independently_probed is False


def test_components_dedupe_preserves_order():
    row = _cap("a", ["core", "api", "core"])
    assert row.components == ["core", "api"]
    assert row.cross_component is True


def test_seam_breakdown_keys():
    breakdown = seam_breakdown(
        _run("seam_false_stop_claims_block"))
    assert breakdown["fcr_share"] == pytest.approx(0.7)
    assert breakdown["false_stop_count"] == 3
    assert breakdown["near_miss_count"] == 2
    assert breakdown["seam_uncovered_count"] == 0


def test_summary_line_and_to_dict():
    receipt = _receipt("seam_false_stop_claims_block")
    text = summary(receipt)
    assert "seam_false_stop_claims_block: BLOCK" in text
    assert "false-stops 3" in text
    payload = receipt.to_dict()
    assert payload["verdict"] == "BLOCK"
    assert payload["stats"]["denominators"]["fcr_share"]
    assert payload["prior_art"][0]["name"] == "SpecBench"
    assert receipt["name"] == "seam_false_stop_claims_block"


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios())
    by_name = dict((row["scenario"], row) for row in rows)
    assert by_name["clean_delivery_ready"]["verdict"] == "READY"
    assert by_name["seam_false_stop_claims_block"][
        "false_stop_count"] == 3
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "seam_miss_receipt"
               for row in rows)


def test_every_scenario_verdict_pinned():
    expected = {
        "clean_delivery_ready": "READY",
        "seam_false_stop_claims_block": "BLOCK",
        "honest_probe_failures_review": "REVIEW",
        "unprobed_capabilities_review": "REVIEW",
        "complete_claim_over_unprobed_block": "BLOCK",
        "uncovered_and_failed_seams_review": "REVIEW",
        "claimed_fcr_mismatch_blocks": "BLOCK",
        "claimed_fcr_within_tolerance_ready": "READY",
        "generic_headline_over_incomplete_block": "BLOCK",
        "headline_without_measurement_block": "BLOCK",
        "empty_case_review": "REVIEW",
        "non_independent_probe_review": "REVIEW",
        "no_seam_rows_for_cross_review": "REVIEW",
        "no_headline_presented_review": "REVIEW",
    }
    actual = dict((run.name, audit_seam_miss(run).verdict)
                  for run in reference_scenarios())
    assert actual == expected
