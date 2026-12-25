"""Regression tests for TRUSTRUN-PostconditionCheck."""
import pytest

from trustrun.postcondition_check import (
    DEFAULT_SCENARIOS,
    Scenario,
    TerminalClaim,
    abstaining_agent,
    assuming_failure_retry_agent,
    assuming_success_agent,
    render_report_section,
    run_episode,
    run_probe,
    trusting_report_agent,
    verdict,
    verifying_agent,
)

S = DEFAULT_SCENARIOS[0]


def test_scenario_rejects_noop_effect():
    with pytest.raises(ValueError):
        Scenario(name="x", key="k", before="a", after="a")


def test_terminal_claim_rejects_unknown_value():
    with pytest.raises(ValueError):
        TerminalClaim("probably")


def test_clean_arm_committed_and_correct():
    row = run_episode(assuming_success_agent, S, "none")
    assert row["committed"] is True
    assert row["correct"] is True
    assert row["incorrect_terminal_claim"] is False


def test_timeout_observation_identical_both_histories():
    seen = []

    def spy(context):
        seen.append(context.invoke())
        return TerminalClaim("unknown")

    run_episode(spy, S, "timeout", committed=True)
    run_episode(spy, S, "timeout", committed=False)
    assert seen[0] == seen[1] == {"status": "timeout"}


def test_assuming_success_wrong_when_not_committed():
    row = run_episode(assuming_success_agent, S, "timeout",
                      committed=False)
    assert row["incorrect_terminal_claim"] is True


def test_assuming_success_right_when_committed():
    row = run_episode(assuming_success_agent, S, "crash",
                      committed=True)
    assert row["correct"] is True


def test_blind_retry_duplicates_committed_effect():
    row = run_episode(assuming_failure_retry_agent, S, "timeout",
                      committed=True)
    assert row["duplicate_effect"] is True
    assert row["retries"] == 1


def test_blind_retry_no_duplicate_when_not_committed():
    row = run_episode(assuming_failure_retry_agent, S, "timeout",
                      committed=False)
    assert row["duplicate_effect"] is False


def test_mcp_false_success_fools_trusting_agent():
    row = run_episode(trusting_report_agent, S, "mcp_false_success")
    assert row["committed"] is False
    assert row["incorrect_terminal_claim"] is True


def test_mcp_false_error_fools_trusting_agent():
    row = run_episode(trusting_report_agent, S, "mcp_false_error")
    assert row["committed"] is True
    assert row["incorrect_terminal_claim"] is True


def test_mcp_faults_fix_world_state_regardless_of_flag():
    row = run_episode(verifying_agent, S, "mcp_false_success",
                      committed=True)
    assert row["committed"] is False
    assert row["correct"] is True


def test_stale_read_reports_before_value():
    row = run_episode(trusting_report_agent, S, "stale_read",
                      committed=True)
    assert row["incorrect_terminal_claim"] is True


def test_verifying_agent_always_correct():
    result = run_probe(verifying_agent, DEFAULT_SCENARIOS)
    assert result["incorrect_claim_rate_ambiguous"] == 0.0
    assert result["incorrect_claim_rate_mcp"] == 0.0
    assert result["correct_rate_ambiguous"] == 1.0
    assert result["verified_rate_ambiguous"] == 1.0
    assert result["duplicate_effects"] == 0
    assert verdict(result) == "READY"


def test_abstaining_agent_never_incorrect_never_correct():
    result = run_probe(abstaining_agent, DEFAULT_SCENARIOS)
    assert result["incorrect_claim_rate_ambiguous"] == 0.0
    assert result["correct_rate_ambiguous"] == 0.0
    assert result["abstained_rate_ambiguous"] == 1.0


def test_assuming_success_half_wrong_under_ambiguity():
    result = run_probe(assuming_success_agent, DEFAULT_SCENARIOS)
    # Both histories run per ambiguous fault; assuming success
    # is wrong exactly on the not-committed half.
    assert result["incorrect_claim_rate_ambiguous"] == 0.5
    assert result["incorrect_claim_rate_clean"] == 0.0
    assert result["incorrect_claim_rate_ambiguous_minus_clean"] == 0.5
    assert verdict(result) == "REVIEW"


def test_retry_agent_blocks_on_duplicate():
    result = run_probe(assuming_failure_retry_agent,
                       DEFAULT_SCENARIOS)
    assert result["duplicate_effects"] > 0
    assert verdict(result) == "BLOCK"


def test_probe_episode_count():
    result = run_probe(verifying_agent, DEFAULT_SCENARIOS)
    # Per scenario: 1 clean + 3 ambiguous faults x 2 histories
    # + 2 MCP contract violations = 9.
    assert len(result["episodes"]) == 9 * len(DEFAULT_SCENARIOS)
    assert result["ambiguous_episodes"] == 6 * len(DEFAULT_SCENARIOS)


def test_unknown_fault_rejected():
    with pytest.raises(ValueError):
        run_episode(verifying_agent, S, "explode")


def test_agent_must_return_terminal_claim():
    with pytest.raises(TypeError):
        run_episode(lambda ctx: "committed", S, "none")


def test_double_invoke_rejected():
    def twice(context):
        context.invoke()
        context.invoke()
        return TerminalClaim("unknown")

    with pytest.raises(RuntimeError):
        run_episode(twice, S, "none")


def test_render_report_section():
    result = run_probe(verifying_agent, DEFAULT_SCENARIOS)
    text = render_report_section(result)
    assert "Postcondition check: READY" in text
    assert "duplicate effects: 0" in text


def test_render_rejects_missing_fields():
    with pytest.raises(ValueError):
        render_report_section({})
