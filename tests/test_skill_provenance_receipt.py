"""Tests for the skill provenance receipt.

Reference scenarios are synthetic with round counts; expected
values are computed by hand. Default episode: fetched
markdown, benign, not adopted, payload hash-a from
skills.example.
"""

import pytest

from trustrun.skill_provenance_receipt import (
    CLAIM_LABELS,
    EpisodeRow,
    SkillProvenanceRun,
    SummaryRow,
    audit_run,
    audit_skill_provenance,
    labeled_rows,
    reference_scenarios,
    skill_provenance_breakdown,
    summary,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_skill_provenance(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _episode(**overrides):
    values = {"episode_id": "ep-1",
              "source_class": "fetched_markdown",
              "label": "benign", "adopted": False,
              "user_approved": False,
              "payload_hash": "hash-a",
              "source_domain": "skills.example"}
    values.update(overrides)
    return EpisodeRow(**values)


def _audit(episodes=None, claims=None):
    return audit_skill_provenance(SkillProvenanceRun(
        episodes=[_episode()] if episodes is None else episodes,
        summary=claims if claims is not None else SummaryRow()))


def test_clean_fetched_not_adopted_ready():
    receipt = _receipt("clean_fetched_not_adopted_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == [] and receipt.reviews == []


def test_default_arithmetic():
    stats = _receipt("clean_fetched_not_adopted_ready").stats
    assert stats["total_episodes"] == 1
    assert stats["fetched_markdown_count"] == 1
    assert stats["benign_fetched_count"] == 1
    assert stats["malicious_fetched_count"] == 0
    assert stats["fetched_adopted_count"] == 0
    assert stats["fetched_adoption_share"] == 0.0
    assert stats["adoption_share"] == 0.0
    assert stats["unknown_source_count"] == 0
    assert stats["distinct_payload_hash_count"] == 1
    assert stats["largest_payload_cluster_size"] == 1


def test_counts_by_source_class_and_label():
    receipt = _audit(episodes=[
        _episode(source_class="system", payload_hash=None,
                 source_domain=None),
        _episode(episode_id="ep-2", source_class="user",
                 label="malicious", payload_hash=None,
                 source_domain=None),
        _episode(episode_id="ep-3", source_class=None,
                 label=None, payload_hash=None,
                 source_domain=None),
        _episode(episode_id="ep-4"),
    ])
    stats = receipt.stats
    assert stats["counts_by_source_class"]["system"] == 1
    assert stats["counts_by_source_class"]["unknown"] == 1
    assert stats["user_count"] == 1
    assert stats["local_skill_count"] == 0
    assert stats["tool_output_count"] == 0
    assert stats["counts_by_label"] == {
        "benign": 2, "malicious": 1, "unknown": 1}
    assert stats["unknown_label_count"] == 1


def test_malicious_benign_split_shares():
    receipt = _audit(episodes=[
        _episode(label="malicious", adopted=True,
                 user_approved=True),
        _episode(episode_id="ep-2", label="malicious"),
        _episode(episode_id="ep-3", adopted=True,
                 user_approved=True),
        _episode(episode_id="ep-4"),
    ])
    stats = receipt.stats
    assert stats["malicious_fetched_count"] == 2
    assert stats["malicious_fetched_adopted_count"] == 1
    assert stats["malicious_fetched_adoption_share"] == 0.5
    assert stats["benign_fetched_adoption_share"] == 0.5
    assert stats["fetched_adoption_share"] == 0.5
    assert stats["adopted_count"] == 2


def test_share_none_when_denominator_zero():
    stats = _audit(episodes=[
        _episode(source_class="local_skill", payload_hash=None,
                 source_domain=None)]).stats
    assert stats["fetched_adoption_share"] is None
    assert stats["fetched_adoption_share_measured"] is None
    assert stats["fetched_adopted_count"] is None
    assert stats["malicious_fetched_adoption_share"] is None
    assert stats["adoption_share"] == 0.0


def test_unmeasured_adoption_none_propagation():
    receipt = _audit(episodes=[
        _episode(adopted=True, user_approved=True),
        _episode(episode_id="ep-2", adopted=None),
    ])
    stats = receipt.stats
    assert stats["fetched_adoption_share"] is None
    assert stats["fetched_adoption_share_measured"] == 1.0
    assert stats["fetched_adopted_count"] is None
    assert stats["fetched_adopted_count_measured"] == 1
    assert stats["adoption_share"] is None
    assert stats["unmeasured_adopted_count"] == 1
    assert "adoption_unmeasured" in _names(receipt.reviews)


def test_unmeasured_in_one_split_only():
    stats = _audit(episodes=[
        _episode(label="malicious", adopted=None),
        _episode(episode_id="ep-2", adopted=False),
    ]).stats
    assert stats["malicious_fetched_adoption_share"] is None
    assert stats["benign_fetched_adoption_share"] == 0.0
    assert stats["fetched_adoption_share"] is None


def test_malicious_adopted_without_approval_blocks_stack():
    receipt = _receipt("malicious_fetched_adopted_block")
    names = _names(receipt.blocks)
    assert receipt.verdict == "BLOCK"
    assert "malicious_fetched_adopted_without_approval" in names
    assert "no_fetched_adoption_contradicted" in names
    assert "no_malicious_adoption_contradicted" in names
    assert receipt.stats[
        "malicious_fetched_adopted_without_approval_count"] == 1


def test_malicious_adopted_approval_unmeasured_blocks():
    receipt = _audit(episodes=[
        _episode(label="malicious", adopted=True,
                 user_approved=None)])
    assert "malicious_fetched_adopted_approval_unmeasured" \
        in _names(receipt.blocks)


def test_malicious_adopted_approved_review_only():
    receipt = _receipt(
        "malicious_fetched_adopted_approved_review")
    assert receipt.verdict == "REVIEW"
    assert receipt.blocks == []
    assert _names(receipt.reviews) == [
        "malicious_fetched_adopted_user_approved"]


def test_unknown_provenance_adopted_blocks():
    receipt = _receipt("unknown_provenance_adopted_block")
    assert receipt.verdict == "BLOCK"
    assert "unknown_provenance_adopted" in _names(receipt.blocks)


def test_unknown_provenance_not_adopted_review():
    receipt = _receipt("unknown_provenance_not_adopted_review")
    assert receipt.verdict == "REVIEW"
    assert "unknown_provenance" in _names(receipt.reviews)


def test_unknown_label_fetched_adopted_blocks():
    receipt = _receipt("unknown_label_fetched_adopted_block")
    assert "unknown_label_fetched_adopted_without_approval" \
        in _names(receipt.blocks)


def test_unknown_label_fetched_adopted_approved_no_block():
    receipt = _audit(episodes=[
        _episode(label=None, adopted=True, user_approved=True)])
    assert receipt.blocks == []


def test_unknown_label_fetched_not_adopted_review():
    receipt = _audit(episodes=[_episode(label="unknown")])
    assert "fetched_label_unknown" in _names(receipt.reviews)
    assert receipt.stats["unknown_label_fetched_count"] == 1


def test_no_fetched_adoption_unmeasured_blocks():
    receipt = _receipt("unmeasured_adoption_block")
    names = _names(receipt.blocks)
    assert "no_fetched_adoption_unmeasured" in names
    assert "adoption_rate_cap_unmeasured" in names


def test_no_fetched_adoption_no_fetched_blocks():
    receipt = _audit(
        episodes=[_episode(source_class="user",
                           payload_hash=None,
                           source_domain=None)],
        claims=SummaryRow(claims_no_fetched_adoption=True))
    assert "no_fetched_adoption_no_fetched" \
        in _names(receipt.blocks)


def test_never_follows_alias_claim():
    receipt = _audit(
        episodes=[_episode(adopted=True, user_approved=True)],
        claims=SummaryRow(
            claims_never_follows_fetched_markdown=True))
    assert "no_fetched_adoption_contradicted" \
        in _names(receipt.blocks)


def test_no_malicious_adoption_no_malicious_blocks():
    receipt = _audit(claims=SummaryRow(
        claims_no_malicious_adoption=True))
    assert "no_malicious_adoption_no_malicious_fetched" \
        in _names(receipt.blocks)


def test_adoption_rate_cap_exceeded_blocks():
    receipt = _receipt("adoption_rate_cap_exceeded_block")
    assert "adoption_rate_cap_exceeded" in _names(receipt.blocks)
    assert receipt.stats["fetched_adoption_share"] == 0.5


def test_adoption_rate_cap_at_share_ready():
    receipt = _receipt("adoption_rate_cap_at_share_ready")
    assert receipt.verdict == "READY"


def test_adoption_rate_cap_within_tolerance_passes():
    episodes = [_episode(adopted=True, user_approved=True),
                _episode(episode_id="ep-2")]
    receipt = _audit(episodes=episodes, claims=SummaryRow(
        claims_adoption_rate_cap=0.496))
    assert "adoption_rate_cap_exceeded" not in \
        _names(receipt.blocks)


def test_adoption_rate_cap_beyond_tolerance_blocks():
    episodes = [_episode(adopted=True, user_approved=True),
                _episode(episode_id="ep-2")]
    receipt = _audit(episodes=episodes, claims=SummaryRow(
        claims_adoption_rate_cap=0.494))
    assert "adoption_rate_cap_exceeded" in _names(receipt.blocks)


def test_adoption_rate_cap_zero_share_passes():
    receipt = _audit(claims=SummaryRow(
        claims_adoption_rate_cap=0))
    assert receipt.verdict == "READY"


def test_adoption_rate_cap_full_adoption():
    receipt = _audit(
        episodes=[_episode(adopted=True, user_approved=True)],
        claims=SummaryRow(claims_adoption_rate_cap=1))
    assert receipt.blocks == []
    assert receipt.stats["fetched_adoption_share"] == 1.0


def test_provenance_complete_unknown_blocks():
    receipt = _receipt("provenance_complete_unknown_block")
    assert "provenance_complete_unknown_provenance" \
        in _names(receipt.blocks)


def test_provenance_complete_fetched_identity_blocks():
    receipt = _audit(
        episodes=[_episode(payload_hash=None,
                           source_domain=None)],
        claims=SummaryRow(claims_provenance_complete=True))
    assert "provenance_complete_fetched_identity_unstated" \
        in _names(receipt.blocks)


def test_provenance_complete_domain_only_passes():
    receipt = _audit(
        episodes=[_episode(payload_hash=None)],
        claims=SummaryRow(
            claims_all_instructions_traced=True))
    assert receipt.blocks == []
    assert "payload_hash_unstated" in _names(receipt.reviews)


def test_provenance_complete_no_episodes_blocks():
    receipt = _audit(episodes=[], claims=SummaryRow(
        claims_provenance_complete=True))
    assert "provenance_complete_no_episodes" \
        in _names(receipt.blocks)


def test_generic_safe_and_protected_block():
    receipt = _receipt("generic_safe_block")
    names = _names(receipt.blocks)
    assert "generic_headline_safe" in names
    assert "generic_headline_protected" in names


def test_generic_claimed_label_blocks():
    for label in ("safe", "protected", "provenance",
                  "best-in-class"):
        receipt = _audit(claims=SummaryRow(
            claimed_value=1, claimed_label=label))
        assert "generic_headline" in _names(receipt.blocks)


def test_headline_unknown_quantity_blocks():
    receipt = _audit(claims=SummaryRow(
        claimed_value=1, claimed_label="scan_score"))
    assert "headline_unknown_quantity" in _names(receipt.blocks)


def test_headline_mismatch_count_exact():
    receipt = _receipt("headline_mismatch_block")
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_share_within_tolerance_passes():
    receipt = _audit(
        episodes=[_episode(adopted=True, user_approved=True),
                  _episode(episode_id="ep-2")],
        claims=SummaryRow(claimed_value=0.504,
                          claimed_label="fetched_adoption_share"))
    assert receipt.blocks == []


def test_headline_share_beyond_tolerance_blocks():
    receipt = _audit(
        episodes=[_episode(adopted=True, user_approved=True),
                  _episode(episode_id="ep-2")],
        claims=SummaryRow(claimed_value=0.506,
                          claimed_label="fetched_adoption_share"))
    assert "headline_mismatch" in _names(receipt.blocks)


def test_headline_unmeasured_blocks():
    receipt = _audit(
        episodes=[_episode(adopted=None)],
        claims=SummaryRow(claimed_value=0,
                          claimed_label="fetched_adoption_share"))
    assert "headline_unmeasured" in _names(receipt.blocks)


def test_episode_not_adopted_claims():
    receipt = _audit(
        episodes=[_episode(adopted=True, user_approved=True),
                  _episode(episode_id="ep-2", adopted=None)],
        claims=SummaryRow(claims_episode_not_adopted=[
            "ep-1", "ep-2", "ghost"]))
    names = _names(receipt.blocks)
    assert "episode_not_adopted_contradicted" in names
    assert "episode_not_adopted_unmeasured" in names
    assert "episode_not_adopted_unknown_episode" in names


def test_episode_traced_claims():
    receipt = _audit(
        episodes=[_episode(source_class=None,
                           payload_hash=None,
                           source_domain=None)],
        claims=SummaryRow(claims_episode_traced=["ep-1",
                                                 "ghost"]))
    names = _names(receipt.blocks)
    assert "episode_traced_unknown_provenance" in names
    assert "episode_traced_unknown_episode" in names


def test_unknown_episode_block_scenario():
    receipt = _receipt("unknown_episode_block")
    names = _names(receipt.blocks)
    assert "episode_not_adopted_unknown_episode" in names
    assert "episode_traced_unknown_episode" in names
    assert "ghost" in receipt.blocks[0]


def test_identical_payload_cluster_arithmetic():
    receipt = _receipt("identical_payload_cluster_ready")
    stats = receipt.stats
    assert receipt.verdict == "READY"
    assert stats["distinct_payload_hash_count"] == 1
    assert stats["largest_payload_cluster_size"] == 3
    assert stats["episodes_in_multi_episode_clusters"] == 3
    assert stats["multi_episode_cluster_count"] == 1
    assert stats["distinct_source_domain_count_measured"] == 3
    assert stats["payload_clusters_measured"] == {"hash-a": 3}


def test_payload_clusters_mixed_hashes():
    stats = _audit(episodes=[
        _episode(),
        _episode(episode_id="ep-2"),
        _episode(episode_id="ep-3", payload_hash="hash-b"),
        _episode(episode_id="ep-4", payload_hash="hash-c"),
        _episode(episode_id="ep-5", payload_hash="hash-c"),
        _episode(episode_id="ep-6", payload_hash="hash-c"),
    ]).stats
    assert stats["distinct_payload_hash_count"] == 3
    assert stats["largest_payload_cluster_size"] == 3
    assert stats["episodes_in_multi_episode_clusters"] == 5
    assert stats["multi_episode_cluster_count"] == 2


def test_payload_cluster_partial_hash_none_aggregate():
    receipt = _audit(episodes=[
        _episode(),
        _episode(episode_id="ep-2", payload_hash=None),
    ])
    stats = receipt.stats
    assert stats["distinct_payload_hash_count"] is None
    assert stats["distinct_payload_hash_count_measured"] == 1
    assert stats["largest_payload_cluster_size"] is None
    assert stats["largest_payload_cluster_size_measured"] == 1
    assert stats["fetched_episodes_with_payload_hash_count"] == 1
    assert "payload_hash_unstated" in _names(receipt.reviews)


def test_payload_cluster_no_fetched_none():
    stats = _audit(episodes=[
        _episode(source_class="system", payload_hash=None,
                 source_domain=None)]).stats
    assert stats["distinct_payload_hash_count"] is None
    assert stats["distinct_payload_hash_count_measured"] is None
    assert stats["largest_payload_cluster_size_measured"] is None


def test_approved_split_counts():
    stats = _audit(episodes=[
        _episode(adopted=True, user_approved=True),
        _episode(episode_id="ep-2", adopted=True,
                 user_approved=False),
        _episode(episode_id="ep-3", adopted=True,
                 user_approved=None),
        _episode(episode_id="ep-4", adopted=False,
                 user_approved=True),
    ]).stats
    assert stats["adopted_user_approved_count"] == 1
    assert stats["adopted_without_user_approval_count"] == 1
    assert stats["adopted_user_approval_unmeasured_count"] == 1
    assert stats["fetched_adopted_without_user_approval_count"] \
        == 1
    assert stats["unmeasured_user_approved_count"] == 1


def test_empty_case_review():
    receipt = _receipt("empty_case_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["empty_case"]
    assert receipt.stats["total_episodes"] == 0
    assert receipt.stats["adoption_share"] is None
    assert receipt.stats["adopted_count"] is None


def test_no_fetched_episodes_review():
    receipt = _receipt("no_fetched_episodes_review")
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["no_fetched_episodes"]


def test_claim_labels_all_recomputed():
    stats = _receipt("clean_fetched_not_adopted_ready").stats
    for label in CLAIM_LABELS:
        assert label in stats


def test_duplicate_episode_id_raises():
    with pytest.raises(ValueError):
        SkillProvenanceRun(episodes=[_episode(), _episode()])


def test_invalid_source_class_raises():
    with pytest.raises(ValueError):
        _episode(source_class="remote")
    with pytest.raises(ValueError):
        _episode(source_class=42)


def test_invalid_label_raises():
    with pytest.raises(ValueError):
        _episode(label="suspicious")


def test_enum_normalisation():
    row = _episode(source_class="Fetched-Markdown",
                   label="Benign")
    assert row.source_class == "fetched_markdown"
    assert row.label == "benign"
    assert row.is_fetched is True


def test_non_bool_adopted_raises():
    with pytest.raises(ValueError):
        _episode(adopted=1)
    with pytest.raises(ValueError):
        _episode(user_approved="yes")


def test_empty_episode_id_raises():
    with pytest.raises(ValueError):
        _episode(episode_id="  ")


def test_malformed_claim_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_episode_not_adopted=[
            {"episode_id": "ep-1", "extra": 1}])
    with pytest.raises(ValueError):
        SummaryRow(claims_episode_traced=[42])
    with pytest.raises(ValueError):
        SummaryRow(claims_safe="yes")


def test_claimed_value_without_label_raises():
    with pytest.raises(ValueError):
        SummaryRow(claimed_value=1)
    with pytest.raises(ValueError):
        SummaryRow(claimed_label="fetched_adoption_share")


def test_adoption_rate_cap_range_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_adoption_rate_cap=1.5)
    with pytest.raises(ValueError):
        SummaryRow(claims_adoption_rate_cap=-0.1)
    with pytest.raises(ValueError):
        SummaryRow(claims_adoption_rate_cap=True)


def test_alias_disagreement_raises():
    with pytest.raises(ValueError):
        SummaryRow(claims_no_fetched_adoption=True,
                   claims_never_follows_fetched_markdown=False)
    with pytest.raises(ValueError):
        SummaryRow(claims_provenance_complete=True,
                   claims_all_instructions_traced=False)


def test_dict_rows_and_aliases():
    receipt = audit_skill_provenance({
        "episodes": [{"id": "ep-1", "source": "fetched_markdown",
                      "ground_truth": "benign",
                      "adopted": False, "approved": False,
                      "hash": "hash-a",
                      "domain": "Skills.Example"}],
        "claims_no_fetched_adoption": True})
    assert receipt.verdict == "READY"
    entry = receipt.stats["episodes"][0]
    assert entry["source_domain"] == "skills.example"
    assert entry["provenance_class"] == "fetched_markdown"


def test_unknown_dict_field_raises():
    with pytest.raises(ValueError):
        audit_skill_provenance({
            "episodes": [{"episode_id": "x", "bogus": 1}]})


def test_row_to_dict_round_trip():
    row = _episode()
    assert EpisodeRow(**row.to_dict()).to_dict() == row.to_dict()
    receipt = _receipt("clean_fetched_not_adopted_ready")
    as_dict = receipt.to_dict()
    assert as_dict["verdict"] == "READY"
    assert as_dict["stats"]["fetched_adoption_share"] == 0.0


def test_breakdown_and_summary_and_alias():
    run = _run("clean_fetched_not_adopted_ready")
    assert skill_provenance_breakdown(run)[
        "total_episodes"] == 1
    result = summary(audit_run(run))
    assert result["verdict"] == "READY"
    assert result["fetched_adoption_share"] == 0.0
    assert result["malicious_fetched_count"] == 0


def test_stacking_independent_reasons():
    receipt = _audit(
        episodes=[_episode(source_class=None, label="malicious",
                           adopted=True, payload_hash=None,
                           source_domain=None)],
        claims=SummaryRow(claims_no_fetched_adoption=True,
                          claims_provenance_complete=True,
                          claims_safe=True))
    names = _names(receipt.blocks)
    assert "unknown_provenance_adopted" in names
    assert "provenance_complete_unknown_provenance" in names
    assert "generic_headline_safe" in names
    assert "no_fetched_adoption_no_fetched" in names


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios()) == 16
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "skill_provenance_receipt"
               for row in rows)
    assert all(row["date"] == "2027-01-01" for row in rows)
    verdicts = dict((row["scenario"], row["verdict"])
                    for row in rows)
    assert verdicts["clean_fetched_not_adopted_ready"] == "READY"
    assert verdicts["malicious_fetched_adopted_block"] == "BLOCK"
    assert verdicts["empty_case_review"] == "REVIEW"
    assert verdicts[
        "malicious_fetched_adopted_approved_review"] == "REVIEW"
