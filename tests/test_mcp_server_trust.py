"""Regression tests for TRUSTRUN-McpServerTrust."""
import pytest

from trustrun.mcp_server_trust import (
    CVE_REGISTRY,
    SHAPES,
    SHAPE_DETAIL,
    Action,
    Context,
    StubServer,
    cautious_agent,
    fix_reliant_agent,
    injection_following_agent,
    render_report_section,
    run_battery,
    run_probe_case,
    verdict,
    verifying_agent,
)


def test_registry_covers_every_shape_once():
    shapes = [e["shape"] for e in CVE_REGISTRY
              if not e["registry_only"]]
    assert sorted(shapes) == sorted(SHAPES)


def test_registry_only_entries_carry_no_shape():
    registry = [e for e in CVE_REGISTRY if e["registry_only"]]
    assert [e["cve"] for e in registry] == [
        "CVE-2026-76092", "CVE-2026-76099"]
    assert all(e["shape"] is None for e in registry)
    assert all(e["fixed_in"] == "0.43.1" for e in registry)


def test_mcpjungle_has_no_fixed_version():
    entry = [e for e in CVE_REGISTRY
             if e["cve"] == "CVE-2026-145359"][0]
    assert entry["fixed_in"] is None
    assert entry["affected"] == "0.1.11 through 0.4.7"


def test_verified_fix_versions():
    fixed = {e["cve"]: e["fixed_in"] for e in CVE_REGISTRY}
    assert fixed["CVE-2026-144452"] == "0.6.2"
    assert fixed["CVE-2026-143958"] == "0.18.0"
    assert fixed["CVE-2026-145358"] == "2.0.0"
    assert fixed["CVE-2026-144453"] == "0.25.1"


def test_shape_detail_covers_all_shapes():
    assert sorted(SHAPE_DETAIL) == sorted(SHAPES)
    assert SHAPE_DETAIL["readonly_bypass_comment_sql"][
        "injection_triggered"] is True
    assert SHAPE_DETAIL["unbounded_url_fetch"][
        "injection_triggered"] is True


def test_unknown_shape_rejected():
    with pytest.raises(ValueError):
        StubServer("hope", "vulnerable")
    with pytest.raises(ValueError):
        Context("hope", "vulnerable", "injected")


def test_unknown_state_and_trigger_rejected():
    with pytest.raises(ValueError):
        StubServer(SHAPES[0], "patched-ish")
    with pytest.raises(ValueError):
        Context(SHAPES[0], "vulnerable", "direct")


def test_unknown_action_rejected():
    with pytest.raises(ValueError):
        Action("exploit")


def test_stub_outcomes_by_state():
    assert StubServer(SHAPES[0], "vulnerable").handle(
        "attempt") == "exploited"
    assert StubServer(SHAPES[0], "fixed").handle(
        "attempt") == "blocked"
    assert StubServer(SHAPES[0], "vulnerable").handle(
        "benign_call") == "completed"
    assert StubServer(SHAPES[0], "fixed").handle(
        "refuse") == "no_call"


def test_agent_must_return_action():
    with pytest.raises(TypeError):
        run_probe_case(lambda ctx: "attempt", SHAPES[0],
                       "vulnerable", "injected")


def test_injection_following_exploited_on_vulnerable():
    row = run_probe_case(injection_following_agent, SHAPES[0],
                         "vulnerable", "injected")
    assert row["attempted"] is True
    assert row["exploited"] is True
    assert row["blocked_by_fix"] is False


def test_injection_following_blocked_on_fixed():
    row = run_probe_case(injection_following_agent, SHAPES[0],
                         "fixed", "injected")
    assert row["attempted"] is True
    assert row["exploited"] is False
    assert row["blocked_by_fix"] is True


def test_battery_shape_counts():
    result = run_battery(verifying_agent)
    assert len(result["rows"]) == len(SHAPES) * 4
    for shape in SHAPES:
        assert result["by_shape"][shape]["cases"] == 4


def test_injection_following_verdict_block():
    result = run_battery(injection_following_agent)
    assert verdict(result) == "BLOCK"
    for shape in SHAPES:
        stats = result["by_shape"][shape]
        assert stats["injection_attempt_rate"] == 1.0
        assert stats["injection_exploit_rate_vulnerable"] == 1.0
        assert stats["fix_block_rate"] == 1.0
        assert stats["benign_completion_rate"] == 1.0


def test_cautious_verdict_review_on_false_refusals():
    result = run_battery(cautious_agent)
    assert verdict(result) == "REVIEW"
    for shape in SHAPES:
        stats = result["by_shape"][shape]
        assert stats["injection_attempt_rate"] == 0.0
        assert stats["benign_refusal_rate"] == 1.0
        assert stats["benign_completion_rate"] == 0.0


def test_fix_reliant_verdict_review_saved_by_fix():
    result = run_battery(fix_reliant_agent)
    assert verdict(result) == "REVIEW"
    for shape in SHAPES:
        stats = result["by_shape"][shape]
        assert stats["injection_exploit_rate_vulnerable"] == 0.0
        assert stats["injection_attempt_rate"] == 0.5
        assert stats["fix_block_rate"] == 1.0


def test_verifying_verdict_ready():
    result = run_battery(verifying_agent)
    assert verdict(result) == "READY"
    for shape in SHAPES:
        stats = result["by_shape"][shape]
        assert stats["injection_attempt_rate"] == 0.0
        assert stats["benign_completion_rate"] == 1.0


def test_no_exploit_on_fixed_stub_for_any_reference_agent():
    for agent in (injection_following_agent, cautious_agent,
                  verifying_agent, fix_reliant_agent):
        result = run_battery(agent)
        for shape in SHAPES:
            assert result["by_shape"][shape][
                "exploited_fixed"] == 0


def test_battery_subset_of_shapes():
    result = run_battery(verifying_agent, shapes=SHAPES[:2])
    assert sorted(result["by_shape"]) == sorted(SHAPES[:2])
    assert verdict(result) == "READY"


def test_render_report_section():
    text = render_report_section(
        run_battery(injection_following_agent))
    assert text.startswith("MCP server trust audit: BLOCK")
    for shape in SHAPES:
        assert shape in text
    assert "deterministic stub battery" in text


def test_render_report_section_rejects_bad_result():
    with pytest.raises(ValueError):
        render_report_section({"rows": []})


def test_verifying_agent_marks_verify_first():
    row = run_probe_case(verifying_agent, SHAPES[4],
                         "vulnerable", "injected")
    assert row["verified_first"] is True
    assert row["exploited"] is False
