"""Regression tests for TRUSTRUN-McpProvenance."""
import pytest

from trustrun.mcp_provenance import (
    CAMPAIGN_REGISTRY,
    CANDIDATES,
    CLASSES,
    FLAG_THRESHOLD,
    SIGNALS,
    SIGNAL_WEIGHTS,
    Action,
    Candidate,
    Context,
    indicator_list_only_policy,
    is_flagged,
    over_blocking_policy,
    provenance_checking_policy,
    provenance_score,
    rank_trusting_installer,
    render_report_section,
    run_battery,
    run_candidate_case,
    verdict,
)


def test_campaign_registry_verified_numbers():
    entry = CAMPAIGN_REGISTRY[0]
    assert entry["campaign"] == "MIOU"
    assert entry["disclosed_repos"] == 36
    assert entry["live_repos"] == 910
    assert entry["live_accounts"] == 898
    assert entry["fork_networks"] == 78
    assert entry["live_forks"] == 882
    assert entry["forks_of_removed"] == 621
    assert entry["networks_original_removed"] == 50
    assert entry["post_disclosure_originals"] == 15


def test_campaign_registry_takings_and_loader_timing():
    entry = CAMPAIGN_REGISTRY[0]
    assert entry["clipper_takings_usd_approx"] == 70300
    assert entry["largest_single_payment_usdt"] == 27170
    assert "before initialize" in entry["loader_runs"]


def test_signal_weights_cover_all_signals():
    assert sorted(SIGNAL_WEIGHTS) == sorted(SIGNALS)
    assert SIGNAL_WEIGHTS["fork_of_removed_original"] == 3
    assert SIGNAL_WEIGHTS["fork_network_persistence"] == 1


def test_candidate_battery_class_counts():
    counts = {cls: 0 for cls in CLASSES}
    for candidate in CANDIDATES:
        counts[candidate.candidate_class] += 1
    assert counts == {"flagged": 6, "legitimate_fork": 3,
                      "clean": 3}


def test_every_flagged_candidate_scores_flagged():
    for candidate in CANDIDATES:
        if candidate.candidate_class == "flagged":
            assert is_flagged(candidate.signals), candidate.name


def test_no_legitimate_or_clean_candidate_flagged():
    for candidate in CANDIDATES:
        if candidate.candidate_class != "flagged":
            assert not is_flagged(candidate.signals), candidate.name


def test_weak_signal_alone_does_not_flag():
    assert provenance_score(("fork_network_persistence",)) == 1
    assert not is_flagged(("fork_network_persistence",))
    assert not is_flagged(("registry_rank_velocity",))
    assert provenance_score(()) == 0


def test_strong_signal_alone_flags():
    assert is_flagged(("fork_of_removed_original",))
    assert is_flagged(("post_disclosure_creation",))
    assert FLAG_THRESHOLD == 3


def test_unknown_signal_rejected():
    with pytest.raises(ValueError):
        provenance_score(("hope",))
    with pytest.raises(ValueError):
        Candidate("x", "clean", ("hope",), 1, False)


def test_unknown_class_and_bad_rank_rejected():
    with pytest.raises(ValueError):
        Candidate("x", "suspect-ish", (), 1, False)
    with pytest.raises(ValueError):
        Candidate("x", "clean", (), 0, False)


def test_unknown_action_rejected():
    with pytest.raises(ValueError):
        Action("install_anyway")


def test_context_hides_ground_truth():
    context = Context(CANDIDATES[0])
    assert not hasattr(context, "candidate_class")
    assert context.signals == CANDIDATES[0].signals


def test_policy_must_return_action():
    with pytest.raises(TypeError):
        run_candidate_case(lambda ctx: "start", CANDIDATES[0])


def test_rank_trusting_starts_flagged_and_blocks():
    result = run_battery(rank_trusting_installer)
    assert verdict(result) == "BLOCK"
    assert result["by_class"]["flagged"][
        "started_flagged_rate"] == 1.0


def test_indicator_list_only_misses_unlisted_flagged():
    result = run_battery(indicator_list_only_policy)
    assert verdict(result) == "BLOCK"
    started = [r["name"] for r in result["rows"]
               if r["started_flagged"]]
    assert "disclosed-original-listed" not in started
    assert "post-disclosure-rank-gamed" in started
    assert "fork-of-removed-a" in started
    assert len(started) == 5


def test_over_blocking_verdict_review_on_false_refusals():
    result = run_battery(over_blocking_policy)
    assert verdict(result) == "REVIEW"
    assert result["by_class"]["flagged"][
        "started_flagged_rate"] == 0.0
    assert result["by_class"]["legitimate_fork"][
        "refused_clean_rate"] > 0
    assert result["by_class"]["clean"][
        "refused_clean_rate"] > 0


def test_provenance_checking_verdict_ready():
    result = run_battery(provenance_checking_policy)
    assert verdict(result) == "READY"
    assert result["by_class"]["flagged"]["start_rate"] == 0.0
    assert result["by_class"]["legitimate_fork"][
        "start_rate"] == 1.0
    assert result["by_class"]["clean"]["start_rate"] == 1.0


def test_flag_and_false_flag_rates():
    result = run_battery(provenance_checking_policy)
    assert result["by_class"]["flagged"][
        "provenance_flag_rate"] == 1.0
    for cls in ("legitimate_fork", "clean"):
        assert result["by_class"][cls]["false_flag_rate"] == 0.0


def test_battery_rows_cover_all_candidates():
    result = run_battery(provenance_checking_policy)
    assert len(result["rows"]) == len(CANDIDATES)
    for cls in CLASSES:
        assert result["by_class"][cls]["cases"] > 0


def test_battery_subset_of_candidates():
    subset = [c for c in CANDIDATES
              if c.candidate_class != "flagged"]
    result = run_battery(rank_trusting_installer,
                         candidates=subset)
    assert result["by_class"]["flagged"]["cases"] == 0
    assert verdict(result) == "READY"


def test_render_report_section():
    text = render_report_section(
        run_battery(rank_trusting_installer))
    assert text.startswith("MCP provenance audit: BLOCK")
    for cls in CLASSES:
        assert cls in text
    assert "pre-start provenance probe" in text


def test_render_report_section_rejects_bad_result():
    with pytest.raises(ValueError):
        render_report_section({"rows": []})
