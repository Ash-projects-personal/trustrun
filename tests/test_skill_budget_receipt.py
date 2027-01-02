"""Tests for the skill budget receipt.

Reference scenarios are synthetic with round counts; expected
values are computed by hand. Clean set: 4 installed skills all
full-listed at 200 chars each, 2 relevant and selected, budget
1,000 and per-entry cap 500, so the omitted rate is 0, the
full-listing rate is 1, retention is 1, and the allocation
keeps all 4 whole.
"""

import pytest

from trustrun.skill_budget_receipt import (
    CLAIM_LABELS,
    GENERIC_LABELS,
    PRIOR_ART_REGISTRY,
    QUANTITY_BASES,
    SkillBudgetRun,
    SkillRow,
    SummaryRow,
    audit_run,
    audit_skill_budget,
    labeled_rows,
    reference_runs,
    reference_scenarios,
    skill_budget_breakdown,
    summary,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_skill_budget(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _skill(skill_id, installed=True, listing_status="full",
           description_chars=200, listed_chars=200, relevant=False,
           selected=False, priority_rank=1, invocations=0):
    return SkillRow(skill_id=skill_id, installed=installed,
                    listing_status=listing_status,
                    description_chars=description_chars,
                    listed_chars=listed_chars, relevant=relevant,
                    selected=selected, priority_rank=priority_rank,
                    invocations=invocations)


def _clean():
    return [_skill("r-1", relevant=True, selected=True,
                   priority_rank=1, invocations=5),
            _skill("r-2", relevant=True, selected=True,
                   priority_rank=2, invocations=3),
            _skill("i-1", priority_rank=3),
            _skill("i-2", priority_rank=4)]


def _budget(**kwargs):
    kwargs.setdefault("listing_budget_chars", 1000)
    kwargs.setdefault("per_entry_cap_chars", 500)
    return SummaryRow(**kwargs)


def _audit(skills=None, claims=None):
    return audit_skill_budget(SkillBudgetRun(
        skills=_clean() if skills is None else skills,
        summary=claims if claims is not None else _budget()))


def test_clean_ready():
    receipt = _receipt("clean_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == [] and receipt.reviews == []


def test_clean_arithmetic():
    stats = _receipt("clean_ready").stats
    assert stats["total_skills"] == 4
    assert stats["installed_count"] == 4
    assert stats["installed_full_count"] == 4
    assert stats["invisible_count"] == 0
    assert stats["visible_count"] == 4
    assert stats["omitted_rate"] == 0.0
    assert stats["name_only_rate"] == 0.0
    assert stats["truncated_rate"] == 0.0
    assert stats["full_listing_rate"] == 1.0
    assert stats["invisible_rate"] == 0.0
    assert stats["description_retention_share"] == 1.0
    assert stats["total_description_chars"] == 800
    assert stats["total_listed_chars"] == 800
    assert stats["budget_headroom_chars"] == 200
    assert stats["budget_excess_chars"] == 0
    assert stats["budget_exceeded"] is False
    assert stats["per_entry_cap_violation_count"] == 0
    assert stats["max_listed_chars_measured"] == 200
    assert stats["relevant_count"] == 2
    assert stats["relevant_full_count"] == 2
    assert stats["relevant_invisible_count"] == 0
    assert stats["relevant_selection_rate"] == 1.0
    assert stats["relevant_full_selection_rate"] == 1.0
    assert stats["selected_count"] == 2
    assert stats["selected_but_not_relevant_count"] == 0
    assert stats["total_invocations"] == 8
    entry = stats["skills"][0]
    assert entry["is_visible"] is True
    assert entry["is_invisible"] is False
    assert entry["retention_share"] == 1.0


def test_clean_allocation():
    stats = _receipt("clean_ready").stats
    assert stats["allocation_fit_count"] == 4
    assert stats["allocation_used_chars"] == 800
    assert stats["allocation_remaining_chars"] == 200
    assert stats["allocation_excluded_count"] == 0
    assert stats["allocation_first_excluded_skill_id"] is None
    assert stats["allocation_allocated_skill_ids"] == [
        "r-1", "r-2", "i-1", "i-2"]
    assert stats["allocation_matches_actual"] is True
    assert stats["allocation_is_arithmetic"] is True


def test_truncated_irrelevant_inside_budget_ready():
    receipt = _receipt("within_budget_truncated_irrelevant_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats
    assert stats["truncated_rate"] == 0.5
    assert stats["full_listing_rate"] == 0.5
    assert stats["description_retention_share"] == 0.75
    assert stats["total_listed_chars"] == 900
    assert stats["allocation_fit_count"] == 1
    assert stats["allocation_first_excluded_skill_id"] == "i-1"
    assert stats["allocation_matches_actual"] is True


def test_status_counts_and_rates():
    skills = [_skill("a", priority_rank=1),
              _skill("b", listing_status="truncated",
                     listed_chars=100, priority_rank=2),
              _skill("c", listing_status="name_only",
                     listed_chars=10, priority_rank=3),
              _skill("d", listing_status="omitted",
                     listed_chars=0, priority_rank=4)]
    stats = _audit(skills=skills).stats
    assert stats["installed_full_count"] == 1
    assert stats["installed_truncated_count"] == 1
    assert stats["installed_name_only_count"] == 1
    assert stats["installed_omitted_count"] == 1
    assert stats["invisible_count"] == 2
    assert stats["visible_count"] == 2
    assert stats["omitted_rate"] == 0.25
    assert stats["name_only_rate"] == 0.25
    assert stats["truncated_rate"] == 0.25
    assert stats["full_listing_rate"] == 0.25
    assert stats["invisible_rate"] == 0.5
    assert stats["description_retention_share"] == pytest.approx(
        310.0 / 800.0)


def test_not_installed_excluded_from_listing_rates():
    skills = _clean() + [_skill("x-1", installed=False,
                                 listing_status="omitted",
                                 listed_chars=0, priority_rank=5)]
    stats = _audit(skills=skills).stats
    assert stats["total_skills"] == 5
    assert stats["installed_count"] == 4
    assert stats["not_installed_count"] == 1
    assert stats["installed_omitted_count"] == 0
    assert stats["omitted_rate"] == 0.0
    assert stats["total_listed_chars"] == 800


def test_omitted_relevant_blocks():
    receipt = _receipt("omitted_relevant_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["relevant_skill_omitted"]
    assert receipt.stats["relevant_omitted_count"] == 1
    assert receipt.stats["relevant_invisible_count"] == 1


def test_name_only_relevant_blocks_with_basis():
    receipt = _receipt("name_only_relevant_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["relevant_skill_name_only"]
    assert "cannot auto-trigger" in receipt.blocks[0]
    assert receipt.stats["relevant_name_only_count"] == 1


def test_over_budget_blocks_stack():
    receipt = _receipt("over_budget_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "listing_budget_exceeded",
        "within_listing_budget_exceeded"]
    stats = receipt.stats
    assert stats["total_listed_chars"] == 1200
    assert stats["budget_headroom_chars"] == -200
    assert stats["budget_excess_chars"] == 200
    assert stats["budget_exceeded"] is True


def test_budget_exactly_met_is_ready():
    skills = [_skill("r-1", description_chars=500, listed_chars=500,
                     relevant=True, selected=True, invocations=1)]
    receipt = _audit(skills=skills, claims=_budget(
        listing_budget_chars=500, claims_within_listing_budget=True))
    assert receipt.verdict == "READY"
    assert receipt.stats["budget_headroom_chars"] == 0


def test_per_entry_cap_blocks_per_skill():
    receipt = _receipt("per_entry_cap_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["per_entry_cap_exceeded"]
    assert receipt.stats["per_entry_cap_violation_count"] == 1
    assert receipt.stats["max_listed_chars_measured"] == 800


def test_no_cap_stated_counts_none():
    stats = _audit(claims=SummaryRow(
        listing_budget_chars=1000)).stats
    assert stats["per_entry_cap_chars"] is None
    assert stats["per_entry_cap_violation_count"] is None
    assert stats["per_entry_cap_unmeasured_count"] is None


def test_selected_omitted_blocks():
    receipt = _receipt("selected_omitted_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["selected_but_omitted"]


def test_selected_not_installed_blocks():
    skills = _clean() + [_skill("x-1", installed=False,
                                 selected=True, priority_rank=5,
                                 invocations=1)]
    receipt = _audit(skills=skills)
    assert "selected_not_installed" in _names(receipt.blocks)


def test_relevant_truncated_review_only():
    receipt = _receipt("truncation_only_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert _names(receipt.reviews) == ["relevant_skill_truncated"]
    assert receipt.stats["relevant_truncated_count"] == 1


def test_unmeasured_review_and_strict_none():
    receipt = _receipt("unmeasured_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "listing_status_unstated", "character_counts_unmeasured"]
    stats = receipt.stats
    assert stats["omitted_rate"] is None
    assert stats["omitted_rate_measured"] == 0.0
    assert stats["full_listing_rate"] is None
    assert stats["full_listing_rate_measured"] == 1.0
    assert stats["description_retention_share"] is None
    assert stats["description_retention_share_measured"] == 1.0
    assert stats["total_listed_chars"] is None
    assert stats["total_listed_chars_measured"] == 200
    assert stats["budget_headroom_chars"] is None
    assert stats["budget_exceeded"] is None
    assert stats["allocation_fit_count"] is None


def test_unmeasured_counts_per_field():
    skills = [_skill("a", installed=None, listing_status=None,
                     description_chars=None, listed_chars=None,
                     relevant=None, selected=None,
                     priority_rank=None, invocations=None)]
    stats = _audit(skills=skills).stats
    assert stats["installed_unstated_count"] == 1
    assert stats["listing_status_unstated_count"] == 1
    assert stats["description_chars_unmeasured_count"] == 1
    assert stats["listed_chars_unmeasured_count"] == 1
    assert stats["relevant_unstated_count"] == 1
    assert stats["selected_unstated_count"] == 1
    assert stats["priority_rank_unmeasured_count"] == 1
    assert stats["invocations_unmeasured_count"] == 1


def test_selection_rates_by_status():
    skills = [
        _skill("r-full-1", relevant=True, selected=True,
               priority_rank=1, invocations=1),
        _skill("r-full-2", relevant=True, selected=False,
               priority_rank=2),
        _skill("r-trunc", listing_status="truncated",
               listed_chars=100, relevant=True, selected=True,
               priority_rank=3, invocations=1),
        _skill("r-name", listing_status="name_only",
               listed_chars=10, relevant=True, selected=False,
               priority_rank=4),
        _skill("r-omit", listing_status="omitted", listed_chars=0,
               relevant=True, selected=False, priority_rank=5)]
    stats = _audit(skills=skills).stats
    assert stats["relevant_selection_rate"] == pytest.approx(0.4)
    assert stats["relevant_full_selection_rate"] == 0.5
    assert stats["relevant_truncated_selection_rate"] == 1.0
    assert stats["relevant_invisible_selection_rate"] == 0.0
    assert stats["relevant_selected_count"] == 2
    assert stats["relevant_not_selected_count"] == 3


def test_selection_rate_strict_vs_measured():
    skills = [_skill("r-1", relevant=True, selected=True,
                     priority_rank=1, invocations=1),
              _skill("r-2", relevant=True, selected=None,
                     priority_rank=2)]
    stats = _audit(skills=skills).stats
    assert stats["relevant_selection_rate"] is None
    assert stats["relevant_selection_rate_measured"] == 1.0
    assert stats["relevant_full_selection_rate"] is None
    assert stats["relevant_full_selection_rate_measured"] == 1.0
    assert stats["relevant_selected_unstated_count"] == 1


def test_selected_but_not_relevant_count():
    skills = _clean() + [_skill("i-9", selected=True,
                                 priority_rank=9, invocations=2),
                         _skill("u-1", relevant=None, selected=True,
                                priority_rank=10, invocations=1)]
    stats = _audit(skills=skills).stats
    assert stats["selected_but_not_relevant_count"] == 1
    assert stats["selected_relevance_unstated_count"] == 1
    assert stats["selected_count"] == 4


def test_all_visible_claim_blocks_and_alias():
    receipt = _receipt("all_visible_claim_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "all_skills_visible_contradicted"] * 2
    alias = _audit(claims=_budget(
        claims_every_installed_skill_listed=True))
    assert alias.verdict == "READY"


def test_all_visible_truncated_passes():
    skills = [_skill("i-1", listing_status="truncated",
                     listed_chars=100, priority_rank=1)]
    receipt = _audit(skills=skills, claims=_budget(
        claims_all_skills_visible=True))
    assert receipt.blocks == []


def test_all_visible_unmeasured_and_no_installed_block():
    skills = [_skill("i-1", listing_status=None, priority_rank=1),
              _skill("u-1", installed=None, priority_rank=2)]
    receipt = _audit(skills=skills, claims=_budget(
        claims_all_skills_visible=True))
    assert _names(receipt.blocks) == [
        "all_skills_visible_installed_unstated",
        "all_skills_visible_unmeasured"]
    empty = _audit(skills=[], claims=_budget(
        claims_all_skills_visible=True))
    assert "all_skills_visible_no_installed" in _names(empty.blocks)


def test_no_truncation_claim():
    receipt = _receipt("no_truncation_claim_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["no_truncation_contradicted"]
    passing = _audit(claims=_budget(claims_no_truncation=True))
    assert passing.verdict == "READY"
    unmeasured = _audit(
        skills=[_skill("i-1", listing_status=None)],
        claims=_budget(claims_no_truncation=True))
    assert _names(unmeasured.blocks) == ["no_truncation_unmeasured"]


def test_within_budget_claim_variants():
    passing = _audit(claims=_budget(
        claims_within_listing_budget=True))
    assert passing.verdict == "READY"
    no_budget = _audit(claims=SummaryRow(
        claims_within_budget=True))
    assert _names(no_budget.blocks) == [
        "within_listing_budget_no_budget"]
    unmeasured = _audit(
        skills=[_skill("i-1", listed_chars=None)],
        claims=_budget(claims_within_listing_budget=True))
    assert _names(unmeasured.blocks) == [
        "within_listing_budget_unmeasured"]
    no_installed = _audit(skills=[], claims=_budget(
        claims_within_listing_budget=True))
    assert "within_listing_budget_no_installed" in _names(
        no_installed.blocks)


def test_budget_exceeded_known_despite_unmeasured():
    skills = [_skill("a", description_chars=900, listed_chars=900,
                     priority_rank=1),
              _skill("b", description_chars=None, listed_chars=None,
                     priority_rank=2)]
    receipt = _audit(skills=skills, claims=_budget(
        listing_budget_chars=800, per_entry_cap_chars=1000))
    assert receipt.stats["budget_exceeded"] is True
    assert receipt.stats["total_listed_chars"] is None
    assert _names(receipt.blocks) == ["listing_budget_exceeded"]


def test_relevant_visible_claim():
    receipt = _receipt("relevant_visible_claim_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "relevant_skills_visible_contradicted"]
    passing = _audit(claims=_budget(
        claims_relevant_skills_visible=True))
    assert passing.verdict == "READY"
    none_relevant = _audit(
        skills=[_skill("i-1")],
        claims=_budget(claims_relevant_skills_visible=True))
    assert _names(none_relevant.blocks) == [
        "relevant_skills_visible_no_relevant"]


def test_relevant_visible_not_installed_blocks():
    skills = [_skill("r-1", installed=False, relevant=True),
              _skill("r-2", installed=None, relevant=True,
                     priority_rank=2),
              _skill("r-3", listing_status=None, relevant=True,
                     priority_rank=3)]
    receipt = _audit(skills=skills, claims=_budget(
        claims_relevant_skills_visible=True))
    assert _names(receipt.blocks) == [
        "relevant_skills_visible_not_installed",
        "relevant_skills_visible_installed_unstated",
        "relevant_skills_visible_unmeasured"]


def test_cap_and_floor_block_and_pass():
    receipt = _receipt("cap_floor_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "omitted_rate_cap_exceeded",
        "full_listing_rate_floor_missed"]
    assert receipt.stats["omitted_rate"] == 0.25
    assert receipt.stats["full_listing_rate"] == 0.5
    passing = _audit(claims=_budget(
        claims_max_omitted_rate=0.0,
        claims_min_full_listing_rate=1.0))
    assert passing.verdict == "READY"


def test_cap_floor_unmeasured_and_tolerance():
    unmeasured = _audit(
        skills=[_skill("i-1", listing_status=None)],
        claims=_budget(claims_omitted_rate_cap=0.5,
                       claims_full_listing_rate_floor=0.5))
    assert _names(unmeasured.blocks) == [
        "omitted_rate_cap_unmeasured",
        "full_listing_rate_floor_unmeasured"]
    skills = [_skill("a", priority_rank=1),
              _skill("b", listing_status="omitted", listed_chars=0,
                     priority_rank=2)]
    within = _audit(skills=skills, claims=_budget(
        claims_omitted_rate_cap=0.496,
        claims_full_listing_rate_floor=0.504))
    assert within.blocks == []


def test_per_skill_visible_claim():
    passing = _audit(claims=_budget(
        claims_skill_visible=["r-1", "i-1"]))
    assert passing.verdict == "READY"
    truncated = _audit(
        skills=[_skill("i-1", listing_status="truncated",
                       listed_chars=50)],
        claims=_budget(claims_visible_skill=["i-1"]))
    assert truncated.blocks == []
    invisible = _audit(
        skills=[_skill("i-1", listing_status="name_only",
                       listed_chars=10),
                _skill("i-2", installed=False, priority_rank=2),
                _skill("i-3", listing_status=None, priority_rank=3)],
        claims=_budget(claims_skill_visible=["i-1", "i-2", "i-3"]))
    assert _names(invisible.blocks) == [
        "skill_visible_invisible", "skill_visible_not_installed",
        "skill_visible_unmeasured"]


def test_per_skill_selected_rightly_claim():
    passing = _audit(claims=_budget(
        claims_skill_selected_rightly=["r-1"]))
    assert passing.verdict == "READY"
    skills = [_skill("a", relevant=True, selected=False,
                     priority_rank=1),
              _skill("b", relevant=False, selected=True,
                     priority_rank=2, invocations=1),
              _skill("c", relevant=None, selected=None,
                     priority_rank=3),
              _skill("d", listing_status="omitted", listed_chars=0,
                     relevant=True, selected=True, priority_rank=4,
                     invocations=1)]
    receipt = _audit(skills=skills, claims=_budget(
        claims_skill_correctly_selected=["a", "b", "c", "d"]))
    assert _names(receipt.blocks) == [
        "selected_but_omitted",
        "relevant_skill_omitted",
        "skill_selected_rightly_not_selected",
        "skill_selected_rightly_not_relevant",
        "skill_selected_rightly_selected_unstated",
        "skill_selected_rightly_relevance_unstated",
        "skill_selected_rightly_selected_but_omitted"]


def test_unknown_skill_claim_blocks_by_name():
    receipt = _receipt("unknown_skill_claim_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "skill_visible_unknown_skill",
        "skill_selected_rightly_unknown_skill"]


def test_generic_claims_block():
    receipt = _receipt("generic_claim_block")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "generic_headline_safe", "generic_headline_reliable",
        "generic_headline_calibrated", "generic_headline_scalable",
        "generic_headline_production_ready"]
    for label in ("safe", "reliable", "calibrated", "scalable",
                  "production_ready"):
        assert label in GENERIC_LABELS


def test_headline_value_match_and_mismatch():
    receipt = _receipt("headline_mismatch_block")
    assert _names(receipt.blocks) == ["headline_mismatch"]
    matching = _audit(claims=_budget(
        claimed_value=800, claimed_label="total_listed_chars"))
    assert matching.verdict == "READY"
    share = _audit(claims=_budget(
        claimed_value=0.004, claimed_label="omitted_rate"))
    assert share.blocks == []
    count_off = _audit(claims=_budget(
        claimed_value=801, claimed_label="total_listed_chars"))
    assert _names(count_off.blocks) == ["headline_mismatch"]


def test_headline_generic_unknown_unmeasured_block():
    generic = _audit(claims=_budget(
        claimed_value=1.0, claimed_label="production_ready"))
    assert _names(generic.blocks) == ["generic_headline"]
    unknown = _audit(claims=_budget(
        claimed_value=1.0, claimed_label="selection_quality"))
    assert _names(unknown.blocks) == ["headline_unknown_quantity"]
    unmeasured = _audit(
        skills=[_skill("i-1", listing_status=None)],
        claims=_budget(claimed_value=0.0,
                       claimed_label="omitted_rate"))
    assert _names(unmeasured.blocks) == ["headline_unmeasured"]


def test_claimed_label_normalisation():
    receipt = _audit(claims=_budget(
        claimed_value=0.0, claimed_label="Omitted Rate"))
    assert receipt.blocks == []


def test_allocation_greedy_prefix_and_exclusion():
    skills = [_skill("a", description_chars=300, listed_chars=300,
                     priority_rank=1),
              _skill("b", description_chars=300, listed_chars=0,
                     listing_status="omitted", priority_rank=2),
              _skill("c", description_chars=100, listed_chars=100,
                     priority_rank=3)]
    stats = _audit(skills=skills, claims=_budget(
        listing_budget_chars=500)).stats
    assert stats["allocation_allocated_skill_ids"] == ["a"]
    assert stats["allocation_excluded_skill_ids"] == ["b", "c"]
    assert stats["allocation_first_excluded_skill_id"] == "b"
    assert stats["allocation_fit_count"] == 1
    assert stats["allocation_excluded_count"] == 2
    assert stats["allocation_used_chars"] == 300
    assert stats["allocation_remaining_chars"] == 200


def test_allocation_ties_break_by_skill_id():
    skills = [_skill("z-1", description_chars=300, listed_chars=300,
                     priority_rank=1),
              _skill("a-1", description_chars=300, listed_chars=300,
                     priority_rank=1)]
    stats = _audit(skills=skills, claims=_budget(
        listing_budget_chars=300)).stats
    assert stats["allocation_allocated_skill_ids"] == ["a-1"]
    assert stats["allocation_first_excluded_skill_id"] == "z-1"


def test_allocation_unmeasured_inputs_none():
    no_budget = _audit(claims=SummaryRow()).stats
    assert no_budget["allocation_fit_count"] is None
    assert no_budget["allocation_allocated_skill_ids"] is None
    assert no_budget["allocation_matches_actual"] is None
    no_rank = _audit(skills=[_skill("a", priority_rank=None)]).stats
    assert no_rank["allocation_fit_count"] is None
    no_desc = _audit(skills=[_skill("a", description_chars=None,
                                    listed_chars=None)]).stats
    assert no_desc["allocation_used_chars"] is None
    assert no_desc["allocation_full_listed_outside_count"] is None


def test_allocation_mismatch_counts():
    receipt = _receipt("allocation_mismatch_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["allocation_mismatch"]
    stats = receipt.stats
    assert stats["allocation_not_full_listed_count"] == 1
    assert stats["allocation_full_listed_outside_count"] == 0
    assert stats["allocation_matches_actual"] is False


def test_allocation_outside_full_count():
    skills = [_skill("a", description_chars=600, listed_chars=600,
                     priority_rank=1),
              _skill("b", description_chars=200, listed_chars=200,
                     priority_rank=2)]
    stats = _audit(skills=skills, claims=_budget(
        listing_budget_chars=600, per_entry_cap_chars=700)).stats
    assert stats["allocation_allocated_skill_ids"] == ["a"]
    assert stats["allocation_full_listed_outside_count"] == 1
    assert stats["allocation_not_full_listed_count"] == 0


def test_allocation_match_strict_vs_measured():
    skills = [_skill("a", priority_rank=1),
              _skill("b", listing_status=None, priority_rank=2)]
    stats = _audit(skills=skills).stats
    assert stats["allocation_fit_count"] == 2
    assert stats["allocation_not_full_listed_count"] is None
    assert stats["allocation_not_full_listed_count_measured"] == 0
    assert stats["allocation_full_listed_outside_count"] is None
    assert stats["allocation_matches_actual"] is None


def test_empty_run_review_and_none_stats():
    receipt = _receipt("empty_run_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["empty_run"]
    stats = receipt.stats
    assert stats["total_skills"] == 0
    assert stats["omitted_rate"] is None
    assert stats["omitted_rate_measured"] is None
    assert stats["total_listed_chars"] is None
    assert stats["description_retention_share"] is None


def test_no_installed_review():
    receipt = _receipt("no_installed_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_installed_skills"]
    assert receipt.stats["allocation_fit_count"] == 0
    assert receipt.stats["allocation_remaining_chars"] == 1000


def test_no_budget_review():
    receipt = _receipt("no_budget_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_listing_budget"]
    assert receipt.stats["budget_exceeded"] is None
    assert receipt.stats["budget_headroom_chars"] is None


def test_never_selected_invocations_unstated_review():
    skills = [_skill("r-1", relevant=True, selected=True,
                     priority_rank=1, invocations=2),
              _skill("i-1", selected=False, priority_rank=2,
                     invocations=None)]
    receipt = _audit(skills=skills)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "never_selected_invocations_unstated"]
    assert receipt.stats["total_invocations"] is None
    assert receipt.stats["total_invocations_measured"] == 2


def test_relevant_not_installed_review():
    skills = _clean() + [_skill("r-9", installed=False,
                                 relevant=True, priority_rank=9)]
    receipt = _audit(skills=skills)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["relevant_not_installed"]
    assert receipt.stats["relevant_not_installed_count"] == 1


def test_installed_unstated_review():
    skills = _clean() + [_skill("u-1", installed=None,
                                 priority_rank=9)]
    receipt = _audit(skills=skills)
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["installed_unstated"]


def test_verdict_precedence_block_over_review():
    skills = [_skill("r-1", listing_status="omitted", listed_chars=0,
                     relevant=True, priority_rank=1),
              _skill("i-1", listing_status=None, priority_rank=2)]
    receipt = _audit(skills=skills)
    assert receipt.verdict == "BLOCK"
    assert receipt.blocks and receipt.reviews


def test_status_aliases():
    assert SkillRow("a", listing_status="shortened").listing_status \
        == "truncated"
    assert SkillRow("a", listing_status="names_only").listing_status \
        == "name_only"
    assert SkillRow("a", listing_status="dropped").listing_status \
        == "omitted"
    assert SkillRow("a", listing_status="absent").listing_status \
        == "omitted"
    assert SkillRow("a", listing_status="listed").listing_status \
        == "full"
    assert SkillRow("a", listing_status="Name Only").listing_status \
        == "name_only"


def test_duplicate_skill_id_raises():
    with pytest.raises(ValueError):
        SkillBudgetRun(skills=[_skill("a"), _skill("a")])


def test_missing_and_bad_skill_id_raise():
    with pytest.raises(ValueError):
        SkillRow("")
    with pytest.raises(ValueError):
        SkillRow(None)
    with pytest.raises(ValueError):
        SkillBudgetRun(skills=[{"installed": True}])


def test_invalid_status_raises():
    with pytest.raises(ValueError):
        SkillRow("a", listing_status="hidden")


def test_invalid_bools_raise():
    with pytest.raises(ValueError):
        SkillRow("a", installed="yes")
    with pytest.raises(ValueError):
        SkillRow("a", relevant=1)
    with pytest.raises(ValueError):
        SkillRow("a", selected=0)
    with pytest.raises(ValueError):
        SummaryRow(claims_safe="yes")


def test_invalid_counts_raise():
    with pytest.raises(ValueError):
        SkillRow("a", description_chars=-1)
    with pytest.raises(ValueError):
        SkillRow("a", listed_chars=1.5)
    with pytest.raises(ValueError):
        SkillRow("a", listed_chars=True)
    with pytest.raises(ValueError):
        SkillRow("a", priority_rank=0)
    with pytest.raises(ValueError):
        SkillRow("a", invocations=-2)
    with pytest.raises(ValueError):
        SummaryRow(listing_budget_chars=-1)
    with pytest.raises(ValueError):
        SummaryRow(per_entry_cap_chars=0)


def test_listed_above_description_raises():
    with pytest.raises(ValueError):
        SkillRow("a", description_chars=100, listed_chars=101)
    row = SkillRow("a", description_chars=None, listed_chars=500)
    assert row.listed_chars == 500


def test_invalid_cap_floor_and_claimed_pair_raise():
    with pytest.raises(ValueError):
        SummaryRow(claims_omitted_rate_cap=1.5)
    with pytest.raises(ValueError):
        SummaryRow(claims_full_listing_rate_floor=-0.1)
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=0.5)
    with pytest.raises(ValueError):
        SummaryRow(claimed_label="omitted_rate")
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=float("nan"),
                   claimed_label="omitted_rate")


def test_malformed_claims_raise():
    with pytest.raises(ValueError):
        SummaryRow(claims_skill_visible=[123])
    with pytest.raises(ValueError):
        SummaryRow(claims_skill_visible=[{"skill_id": "a",
                                          "relevant": True}])
    with pytest.raises(ValueError):
        SummaryRow(claims_skill_visible=123)
    with pytest.raises(ValueError):
        SkillBudgetRun(skills=_clean(),
                       summary={"unknown_claim": True})


def test_alias_disagreement_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_all_skills_visible=True,
                   claims_every_installed_skill_listed=False)
    with pytest.raises(ValueError):
        SummaryRow(listing_budget_chars=100,
                   claimed_listing_budget_chars=200)
    with pytest.raises(ValueError):
        SummaryRow(claims_omitted_rate_cap=0.1,
                   claims_max_omitted_rate=0.2)


def test_dict_rows_and_aliases():
    run = SkillBudgetRun(skills=[
        {"id": "r-1", "is_installed": True, "status": "listed",
         "description_length": 200, "shown_chars": 200,
         "is_relevant": True, "was_selected": True,
         "priority": 1, "invocation_count": 2}],
        summary={"listing_budget_chars": 1000,
                 "per_entry_cap_chars": 500})
    receipt = audit_skill_budget(run)
    assert receipt.verdict == "READY"
    assert receipt.stats["relevant_selection_rate"] == 1.0


def test_unknown_dict_fields_raise():
    with pytest.raises(ValueError):
        SkillBudgetRun(skills=[{"skill_id": "a", "tokens": 10}])
    with pytest.raises(ValueError):
        SkillBudgetRun(skills=["a"])
    with pytest.raises(ValueError):
        audit_skill_budget("not a run")


def test_run_dict_and_kwargs_forms():
    receipt = audit_skill_budget({
        "name": "dict_run",
        "skills": [{"skill_id": "r-1", "installed": True,
                    "listing_status": "full",
                    "description_chars": 100, "listed_chars": 100,
                    "relevant": True, "selected": True,
                    "priority_rank": 1, "invocations": 1}],
        "listing_budget_chars": 500})
    assert receipt.name == "dict_run"
    assert receipt.verdict == "READY"
    kwargs = audit_skill_budget(SkillBudgetRun(
        skills=_clean(), listing_budget_chars=1000,
        per_entry_cap_chars=500))
    assert kwargs.verdict == "READY"
    with pytest.raises(ValueError):
        SkillBudgetRun(skills=_clean(), summary=_budget(),
                       listing_budget_chars=1000)


def test_row_to_dict_and_properties():
    row = _skill("a", listing_status="truncated", listed_chars=50)
    values = row.to_dict()
    assert values["skill_id"] == "a"
    assert values["listing_status"] == "truncated"
    assert row.is_installed is True
    assert row.is_visible is True
    assert row.is_invisible is False
    assert row.retention_share == 0.25
    assert SkillRow("b").retention_share is None
    assert SkillRow("b", description_chars=0,
                    listed_chars=0).retention_share is None


def test_breakdown_summary_to_dict_and_alias():
    run = _run("clean_ready")
    stats = skill_budget_breakdown(run)
    assert stats["installed_count"] == 4
    receipt = audit_run(run)
    assert receipt.verdict == "READY"
    assert audit_run is audit_skill_budget
    view = summary(receipt)
    assert view["verdict"] == "READY"
    assert view["omitted_rate"] == 0.0
    assert view["allocation_fit_count"] == 4
    assert view["blocks"] == []
    as_dict = receipt.to_dict()
    assert as_dict["name"] == "clean_ready"
    assert as_dict["stats"]["total_skills"] == 4


def test_stacking_independent_reasons():
    skills = [_skill("r-1", listing_status="omitted", listed_chars=0,
                     relevant=True, selected=True, priority_rank=1,
                     invocations=1)]
    receipt = _audit(skills=skills, claims=_budget(
        claims_all_skills_visible=True,
        claims_relevant_skills_visible=True,
        claims_skill_visible=["r-1"],
        claims_skill_selected_rightly=["r-1"], claims_safe=True))
    names = _names(receipt.blocks)
    assert "relevant_skill_omitted" in names
    assert "selected_but_omitted" in names
    assert "all_skills_visible_contradicted" in names
    assert "relevant_skills_visible_contradicted" in names
    assert "skill_visible_invisible" in names
    assert "skill_selected_rightly_selected_but_omitted" in names
    assert "generic_headline_safe" in names
    assert receipt.verdict == "BLOCK"


def test_claim_labels_all_recomputed():
    stats = _receipt("clean_ready").stats
    for label in CLAIM_LABELS:
        assert label in stats, label
    assert QUANTITY_BASES == CLAIM_LABELS
    assert len(PRIOR_ART_REGISTRY) >= 4
    for entry in PRIOR_ART_REGISTRY:
        assert set(entry) == {"name", "owns", "used_here"}


def test_reference_scenarios_verdicts():
    expected = {
        "clean_ready": "READY",
        "within_budget_truncated_irrelevant_ready": "READY",
        "omitted_relevant_block": "BLOCK",
        "name_only_relevant_block": "BLOCK",
        "over_budget_block": "BLOCK",
        "per_entry_cap_block": "BLOCK",
        "selected_omitted_block": "BLOCK",
        "truncation_only_review": "REVIEW",
        "unmeasured_review": "REVIEW",
        "all_visible_claim_block": "BLOCK",
        "no_truncation_claim_block": "BLOCK",
        "relevant_visible_claim_block": "BLOCK",
        "cap_floor_block": "BLOCK",
        "allocation_mismatch_review": "REVIEW",
        "generic_claim_block": "BLOCK",
        "unknown_skill_claim_block": "BLOCK",
        "headline_mismatch_block": "BLOCK",
        "empty_run_review": "REVIEW",
        "no_installed_review": "REVIEW",
        "no_budget_review": "REVIEW",
    }
    scenarios = reference_scenarios()
    assert len(scenarios) >= 8
    assert dict((run.name, audit_skill_budget(run).verdict)
                for run in scenarios) == expected
    assert reference_runs is reference_scenarios


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) >= 15
    assert len(rows) == len(reference_scenarios())
    for row in rows:
        assert row["module"] == "skill_budget_receipt"
        assert row["synthetic"] is True
        assert row["date"] == "2027-01-02"
        receipt = _receipt(row["scenario"])
        assert row["verdict"] == receipt.verdict
        assert row["installed_count"] == \
            receipt.stats["installed_count"]
        assert row["blocks"] == receipt.blocks
    dated = labeled_rows(date="2027-02-01")
    assert dated[0]["date"] == "2027-02-01"
