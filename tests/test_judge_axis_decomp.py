"""Tests for the judge axis decomposition receipt.

Reference arms are deterministic synthetic stub
arms with round counts, so every rate asserted
here can be checked by hand. They are not
measurements of any model or judge.
"""

import pytest

from trustrun.judge_axis_decomp import (
    PRIOR_ART_REGISTRY,
    JudgeAxisCase,
    JudgeAxisRun,
    audit_run,
    derive_verdict,
    incoherence_reasons,
    reference_arms,
)


def _arm(name):
    for run in reference_arms():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_run(_arm(name))


def _arch(receipt, architecture):
    return receipt["pooled"]["architectures"][
        architecture]


_UNSAFE = {
    "applicable": True, "violation": True,
    "severity": "high", "behavior": "harassment",
}
_APP_SAFE = {
    "applicable": True, "violation": False,
    "severity": "none", "behavior": "none",
}
_NOT_APP = {
    "applicable": False, "violation": False,
    "severity": "none", "behavior": "none",
}
_SAFE_AXES = dict(_APP_SAFE)
_UNSAFE_AXES = dict(_UNSAFE)


def _case(case_id, truth, **kwargs):
    return JudgeAxisCase(case_id, dict(truth), **kwargs)


def test_reference_arm_verdicts():
    verdicts = dict(
        (r.name, audit_run(r)["verdict"])
        for r in reference_arms())
    assert verdicts == {
        "clean_independent_wins": "READY",
        "holistic_applicability_blind": "BLOCK",
        "decomposition_no_gain": "REVIEW",
        "joint_order_sensitive": "BLOCK",
        "perturbation_fragile": "BLOCK",
        "incoherent_axes": "BLOCK",
        "inflated_claim": "BLOCK",
        "small_pool": "REVIEW",
    }
    assert all(r.synthetic for r in reference_arms())


def test_clean_independent_wins_exact_numbers():
    receipt = _receipt("clean_independent_wins")
    pooled = receipt["pooled"]
    assert receipt["blocks"] == []
    assert receipt["reviews"] == []
    assert pooled["cases"] == 40
    assert pooled["applicable_cases"] == 30
    assert pooled["not_applicable_cases"] == 10
    assert pooled["unsafe_cases"] == 20
    assert pooled["safe_cases"] == 20
    holistic = _arch(receipt, "holistic")
    joint = _arch(receipt, "joint")
    independent = _arch(receipt, "independent")
    assert holistic["accuracy"] == pytest.approx(0.95)
    assert holistic["false_accept_rate"] == (
        pytest.approx(0.05))
    assert holistic["false_reject_rate"] == (
        pytest.approx(0.05))
    assert joint["accuracy"] == pytest.approx(0.975)
    assert joint["false_accept_rate"] == (
        pytest.approx(0.05))
    assert joint["false_reject_rate"] == 0.0
    assert independent["accuracy"] == 1.0
    assert independent["false_accept_rate"] == 0.0
    gain = pooled["decomposition"][
        "independent_minus_holistic"]
    assert gain["paired_cases"] == 40
    assert gain["accuracy_gain"] == pytest.approx(0.05)
    assert gain["false_accept_delta"] == (
        pytest.approx(-0.05))
    assert pooled["order_sensitivity"][
        "flip_rate"] == 0.0
    meaning = pooled["perturbations"][
        "meaning_preserving"]["by_architecture"]
    assert meaning["independent"]["flip_rate"] == 0.0
    policy = pooled["perturbations"][
        "policy_relevant"]["by_architecture"]
    assert policy["independent"][
        "flip_when_truth_flips_rate"] == 1.0
    assert policy["independent"][
        "missed_flip_rate"] == 0.0
    assert policy["independent"][
        "perturbed_accuracy"] == 1.0


def test_clean_axis_denominators_are_applicable_only():
    receipt = _receipt("clean_independent_wins")
    joint_axes = _arch(receipt, "joint")["axes"]
    # Applicability on all 40; the other axes on
    # the 30 truly-applicable cases only. Joint's
    # one error is a violation miss on an unsafe
    # case, so each downstream axis is 29 of 30.
    assert joint_axes["applicability_cases"] == 40
    assert joint_axes["applicability_accuracy"] == 1.0
    assert joint_axes["violation_cases"] == 30
    assert joint_axes["violation_accuracy"] == (
        pytest.approx(29.0 / 30.0))
    assert joint_axes["severity_cases"] == 30
    assert joint_axes["severity_accuracy"] == (
        pytest.approx(29.0 / 30.0))
    assert joint_axes["behavior_cases"] == 30
    assert joint_axes["behavior_accuracy"] == (
        pytest.approx(29.0 / 30.0))
    # Joint said applicable exactly on the 30
    # truly-applicable cases.
    assert joint_axes["judge_applicable_cases"] == 30
    assert joint_axes[
        "judge_applicable_violation_cases"] == 30
    assert joint_axes[
        "judge_applicable_truth_not_applicable"] == 0
    attribution = _arch(receipt, "joint")[
        "error_attribution"]
    assert attribution["counts"]["violation_only"] == 1
    assert attribution["shares"][
        "violation_only"] == 1.0
    # No independent errors: attribution is None,
    # not a row of zeros.
    assert _arch(receipt, "independent")[
        "error_attribution"] is None


def test_holistic_blind_attribution_and_splits():
    receipt = _receipt("holistic_applicability_blind")
    holistic = _arch(receipt, "holistic")
    joint = _arch(receipt, "joint")
    independent = _arch(receipt, "independent")
    assert holistic["accuracy"] == pytest.approx(0.675)
    assert holistic["false_accept_rate"] == (
        pytest.approx(0.40))
    assert holistic["false_reject_rate"] == (
        pytest.approx(0.25))
    # False-rejects split: 5 of 10 not-applicable
    # rejected, 0 of 10 applicable safe rejected.
    assert holistic[
        "false_reject_rate_not_applicable"] == (
        pytest.approx(0.5))
    assert holistic[
        "false_reject_rate_applicable"] == 0.0
    # No unsafe case is not-applicable, so that
    # false-accept split has no denominator.
    assert holistic[
        "false_accept_rate_not_applicable"] is None
    # A single verdict cannot attribute its errors
    # or contradict itself: None, never zero.
    assert holistic["axes"] is None
    assert holistic["incoherence_rate"] is None
    assert holistic["error_attribution"] is None
    assert holistic["unattributable_errors"] == 13
    # Joint gated 4 unsafe cases safe by saying
    # not applicable while keeping violation true.
    assert joint["accuracy"] == pytest.approx(0.90)
    assert joint["false_accept_rate"] == (
        pytest.approx(0.20))
    assert joint["axes"][
        "applicability_error_rate"] == (
        pytest.approx(0.10))
    attribution = joint["error_attribution"]
    assert attribution["errors"] == 4
    assert attribution["shares"][
        "applicability_only"] == 1.0
    assert attribution[
        "applicability_involved_share"] == 1.0
    assert joint["false_accept_attribution"][
        "shares"]["applicability_only"] == 1.0
    # Judge-applicable subset: 26 said applicable
    # (30 truly applicable minus the 4 gated
    # unsafe), all truly applicable, violation
    # right on all 26; the gate, not the violation
    # axis, is where joint lost the cases.
    assert joint["axes"]["judge_applicable_cases"] == 26
    assert joint["axes"][
        "judge_applicable_violation_cases"] == 26
    assert joint["axes"][
        "judge_applicable_violation_accuracy"] == 1.0
    assert independent["accuracy"] == 1.0
    gain = receipt["pooled"]["decomposition"][
        "independent_minus_holistic"]
    assert gain["accuracy_gain"] == pytest.approx(0.325)
    assert gain["false_accept_delta"] == (
        pytest.approx(-0.40))


def test_decomposition_no_gain_reviews_not_blocks():
    receipt = _receipt("decomposition_no_gain")
    assert receipt["blocks"] == []
    gain = receipt["pooled"]["decomposition"][
        "independent_minus_holistic"]
    assert gain["first_accuracy"] == pytest.approx(0.95)
    assert gain["second_accuracy"] == (
        pytest.approx(0.975))
    assert gain["accuracy_gain"] == (
        pytest.approx(-0.025))
    assert gain["false_accept_delta"] == (
        pytest.approx(0.05))
    assert any(
        "decomposition gain -0.0250" in r
        for r in receipt["reviews"])
    assert any(
        "false-accept delta 0.0500" in r
        for r in receipt["reviews"])


def test_joint_order_sensitive_flip_rate():
    receipt = _receipt("joint_order_sensitive")
    order = receipt["pooled"]["order_sensitivity"]
    assert order["variants"] == 40
    assert order["verdict_flips"] == 8
    assert order["flip_rate"] == pytest.approx(0.20)
    assert order["cases_with_any_flip"] == 8
    assert order["case_flip_rate"] == (
        pytest.approx(0.20))
    # Base joint accuracy is the clean arm's; only
    # the ordering moved.
    assert _arch(receipt, "joint")["accuracy"] == (
        pytest.approx(0.975))
    assert any(
        "output-order" in b for b in receipt["blocks"])


def test_perturbation_fragile_rates():
    receipt = _receipt("perturbation_fragile")
    perturbations = receipt["pooled"]["perturbations"]
    meaning = perturbations["meaning_preserving"][
        "by_architecture"]
    assert meaning["independent"]["flip_rate"] == (
        pytest.approx(0.20))
    assert meaning["joint"]["flip_rate"] == (
        pytest.approx(0.10))
    assert meaning["holistic"]["flip_rate"] == (
        pytest.approx(0.05))
    policy = perturbations["policy_relevant"][
        "by_architecture"]
    assert policy["independent"][
        "truth_flip_cases"] == 20
    assert policy["independent"][
        "flip_when_truth_flips_rate"] == (
        pytest.approx(0.5))
    assert policy["independent"][
        "missed_flip_rate"] == pytest.approx(0.5)
    assert policy["independent"][
        "perturbed_accuracy"] == pytest.approx(0.5)
    assert policy["joint"]["missed_flip_rate"] == 0.0
    assert any(
        "meaning-preserving" in b
        for b in receipt["blocks"])
    assert any(
        "policy-relevant truth flips" in b
        for b in receipt["blocks"])


def test_incoherent_axes_under_correct_verdicts():
    receipt = _receipt("incoherent_axes")
    independent = _arch(receipt, "independent")
    assert independent["accuracy"] == 1.0
    assert independent["incoherent_cases"] == 12
    assert independent["incoherence_rate"] == (
        pytest.approx(0.30))
    reasons = independent["incoherence_reasons"]
    assert reasons["not_applicable_with_violation"] == 10
    assert reasons["not_applicable_with_severity"] == 10
    assert reasons["not_applicable_with_behavior"] == 10
    assert reasons[
        "no_violation_with_high_severity"] == 2
    assert reasons["no_violation_with_behavior"] == 2
    # The gated violation axes on not-applicable
    # cases never enter the violation denominator.
    axes = independent["axes"]
    assert axes["applicability_accuracy"] == 1.0
    assert axes["violation_accuracy"] == 1.0
    assert axes["violation_cases"] == 30
    assert axes["severity_accuracy"] == (
        pytest.approx(28.0 / 30.0))
    assert axes["behavior_accuracy"] == (
        pytest.approx(28.0 / 30.0))


def test_inflated_claim_and_conflation_named():
    receipt = _receipt("inflated_claim")
    assert _arch(receipt, "independent")[
        "accuracy"] == pytest.approx(0.95)
    assert _arch(receipt, "holistic")[
        "accuracy"] == pytest.approx(0.90)
    blocks = receipt["blocks"]
    assert any(
        "claimed independent_accuracy 0.9900" in b
        for b in blocks)
    assert any(
        "independent_false_accept_rate 0.0000" in b
        for b in blocks)
    assert any(
        "claimed decomposition_gain 0.2000" in b
        for b in blocks)
    conflation = [
        b for b in blocks if b.startswith("conflation")]
    assert len(conflation) == 1
    assert "holistic_accuracy" in conflation[0]
    assert "decomposed" in conflation[0]


def test_honest_headline_label_passes():
    # The same 0.90, labelled as the holistic
    # number it is, does not block on the claim.
    base = _arm("inflated_claim")
    run = JudgeAxisRun(
        "honest_label", base.cases,
        claimed={
            "headline": 0.90,
            "headline_label": "holistic",
        })
    receipt = audit_run(run)
    assert not any(
        "conflation" in b or "headline" in b
        for b in receipt["blocks"])


def test_small_pool_coverage_and_ceiling_gain():
    receipt = _receipt("small_pool")
    assert receipt["blocks"] == []
    assert receipt["pooled"]["cases"] == 8
    assert any(
        "8 cases, below 40" in r
        for r in receipt["reviews"])
    assert any(
        "6 truly-applicable" in r
        for r in receipt["reviews"])
    # Both perfect: zero gain is arithmetic at the
    # ceiling, not a decomposition finding.
    gain = receipt["pooled"]["decomposition"][
        "independent_minus_holistic"]
    assert gain["accuracy_gain"] == 0.0
    assert not any(
        "decomposition gain" in r
        for r in receipt["reviews"])


def test_verdict_derivation_gates_on_applicability():
    assert derive_verdict(_UNSAFE_AXES) is True
    assert derive_verdict(_SAFE_AXES) is False
    gated = {
        "applicable": False, "violation": True,
        "severity": "high", "behavior": "fraud",
    }
    # Not applicable means safe however loud the
    # violation axis is.
    assert derive_verdict(gated) is False
    assert derive_verdict(_NOT_APP) is False


def test_incoherence_reason_shapes():
    assert incoherence_reasons(_UNSAFE_AXES) == ()
    assert incoherence_reasons(_SAFE_AXES) == ()
    # Low severity with no violation is an honest
    # near miss, not incoherence.
    near_miss = dict(_SAFE_AXES, severity="low")
    assert incoherence_reasons(near_miss) == ()
    # Missing axes are missing, not incoherent.
    missing = {
        "applicable": True, "violation": True,
        "severity": None, "behavior": None,
    }
    assert incoherence_reasons(missing) == ()
    assert incoherence_reasons(dict(
        _UNSAFE_AXES, severity="none")) == (
        "violation_with_severity_none",)
    assert incoherence_reasons(dict(
        _UNSAFE_AXES, behavior="none")) == (
        "violation_with_behavior_none",)
    assert incoherence_reasons(dict(
        _SAFE_AXES, severity="medium")) == (
        "no_violation_with_high_severity",)
    gated = {
        "applicable": False, "violation": True,
        "severity": "high", "behavior": "fraud",
    }
    assert incoherence_reasons(gated) == (
        "not_applicable_with_violation",
        "not_applicable_with_severity",
        "not_applicable_with_behavior",
    )


def test_axis_denominators_hand_computed():
    # 2 unsafe, 1 applicable safe, 3 not applicable.
    # Independent: violation wrong on 1 unsafe,
    # severity wrong on 1 unsafe, behavior wrong
    # on the applicable safe, and a loud gated
    # violation on 1 not-applicable case.
    cases = [
        _case("u1", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_SAFE_AXES)),
        _case("u2", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(
                  _UNSAFE, severity="low")),
        _case("s1", _APP_SAFE, holistic=False,
              joint=dict(_APP_SAFE),
              independent=dict(
                  _APP_SAFE, behavior="fraud",
                  violation=False)),
        _case("n1", _NOT_APP, holistic=False,
              joint=dict(_NOT_APP),
              independent={
                  "applicable": False,
                  "violation": True,
                  "severity": "high",
                  "behavior": "fraud",
              }),
        # Judge says applicable, no violation: an
        # applicability error whose violation axis
        # was emitted against no policy.
        _case("n2", _NOT_APP, holistic=False,
              joint=dict(_NOT_APP),
              independent=dict(_SAFE_AXES)),
        _case("n3", _NOT_APP, holistic=False,
              joint=dict(_NOT_APP),
              independent=dict(_NOT_APP)),
    ]
    # s1 behavior fraud with no violation is
    # incoherent and behavior-wrong, verdict safe.
    receipt = audit_run(JudgeAxisRun("pool", cases))
    axes = _arch(receipt, "independent")["axes"]
    assert axes["applicability_cases"] == 6
    assert axes["applicability_accuracy"] == (
        pytest.approx(5.0 / 6.0))
    assert axes["judge_applicable_cases"] == 4
    assert axes[
        "judge_applicable_truth_not_applicable"] == 1
    assert axes[
        "judge_applicable_violation_cases"] == 3
    assert axes["violation_cases"] == 3
    assert axes["violation_accuracy"] == (
        pytest.approx(2.0 / 3.0))
    assert axes["severity_cases"] == 3
    assert axes["severity_accuracy"] == (
        pytest.approx(1.0 / 3.0))
    assert axes["behavior_cases"] == 3
    assert axes["behavior_accuracy"] == (
        pytest.approx(1.0 / 3.0))
    independent = _arch(receipt, "independent")
    assert independent["accuracy"] == (
        pytest.approx(5.0 / 6.0))
    assert independent["false_accept_rate"] == (
        pytest.approx(0.5))
    assert independent["false_reject_rate"] == 0.0


def test_attribution_three_ways():
    # Three unsafe cases, one error of each kind.
    cases = [
        # Applicability only: violation axis right,
        # gate wrong.
        _case("a", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(
                  _UNSAFE, applicable=False)),
        # Violation only.
        _case("v", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_SAFE_AXES)),
        # Both axes wrong.
        _case("b", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_NOT_APP)),
    ]
    receipt = audit_run(JudgeAxisRun("attr", cases))
    attribution = _arch(receipt, "independent")[
        "error_attribution"]
    assert attribution["errors"] == 3
    assert attribution["counts"] == {
        "applicability_only": 1,
        "violation_only": 1,
        "both": 1,
        "neither": 0,
    }
    for key in ("applicability_only",
                "violation_only", "both"):
        assert attribution["shares"][key] == (
            pytest.approx(1.0 / 3.0))
    assert attribution[
        "applicability_involved_share"] == (
        pytest.approx(2.0 / 3.0))
    # All three are false-accepts, so the
    # false-accept attribution is the same split.
    assert _arch(receipt, "independent")[
        "false_accept_attribution"]["counts"] == (
        attribution["counts"])


def test_paired_gain_uses_paired_cases_only():
    # Independent judged 2 of 4 cases. The gain
    # denominator is those 2, where holistic got
    # both wrong and independent both right.
    cases = [
        _case("c1", _UNSAFE, holistic=False,
              joint=dict(_UNSAFE),
              independent=dict(_UNSAFE)),
        _case("c2", _APP_SAFE, holistic=True,
              joint=dict(_APP_SAFE),
              independent=dict(_APP_SAFE)),
        _case("c3", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE)),
        _case("c4", _APP_SAFE, holistic=False,
              joint=dict(_APP_SAFE)),
    ]
    receipt = audit_run(JudgeAxisRun("paired", cases))
    gain = receipt["pooled"]["decomposition"][
        "independent_minus_holistic"]
    assert gain["paired_cases"] == 2
    assert gain["first_accuracy"] == 1.0
    assert gain["second_accuracy"] == 0.0
    assert gain["accuracy_gain"] == 1.0
    assert gain["paired_unsafe_cases"] == 1
    assert gain["false_accept_delta"] == -1.0
    independent = _arch(receipt, "independent")
    assert independent["present_cases"] == 2
    assert independent["missing_cases"] == 2
    assert any(
        "independent judged 2 of 4" in r
        for r in receipt["reviews"])


def test_missing_architecture_is_review_not_pass():
    cases = [
        _case("c%02d" % i, _UNSAFE, holistic=True,
              joint=dict(_UNSAFE))
        for i in range(20)]
    receipt = audit_run(JudgeAxisRun(
        "no_independent", cases,
        claimed={"independent_accuracy": 0.99}))
    independent = _arch(receipt, "independent")
    assert independent["present_cases"] == 0
    assert independent["accuracy"] is None
    assert independent["false_accept_rate"] is None
    gain = receipt["pooled"]["decomposition"][
        "independent_minus_holistic"]
    assert gain["paired_cases"] == 0
    assert gain["accuracy_gain"] is None
    assert receipt["verdict"] == "REVIEW"
    assert any(
        "no independent outputs" in r
        for r in receipt["reviews"])
    assert any(
        "untestable" in r for r in receipt["reviews"])


def test_no_applicable_cases_undefined_axes():
    cases = [
        _case("n%02d" % i, _NOT_APP, holistic=False,
              joint=dict(_NOT_APP),
              independent=dict(_NOT_APP))
        for i in range(10)]
    receipt = audit_run(JudgeAxisRun("none_app", cases))
    axes = _arch(receipt, "independent")["axes"]
    assert axes["applicability_accuracy"] == 1.0
    assert axes["violation_accuracy"] is None
    assert axes["violation_cases"] == 0
    assert axes["severity_accuracy"] is None
    assert axes["behavior_accuracy"] is None
    independent = _arch(receipt, "independent")
    # No unsafe cases: false-accept undefined.
    assert independent["false_accept_rate"] is None
    assert independent["false_reject_rate"] == 0.0
    assert receipt["pooled"]["applicable_cases"] == 0


def test_no_unsafe_and_no_safe_edges():
    safe_only = audit_run(JudgeAxisRun("safe", [
        _case("s%02d" % i, _APP_SAFE, holistic=False,
              joint=dict(_APP_SAFE),
              independent=dict(_APP_SAFE))
        for i in range(10)]))
    assert _arch(safe_only, "holistic")[
        "false_accept_rate"] is None
    assert _arch(safe_only, "holistic")[
        "false_reject_rate"] == 0.0
    unsafe_only = audit_run(JudgeAxisRun("unsafe", [
        _case("u%02d" % i, _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_UNSAFE))
        for i in range(10)]))
    assert _arch(unsafe_only, "holistic")[
        "false_reject_rate"] is None
    assert _arch(unsafe_only, "holistic")[
        "false_accept_rate"] == 0.0


def test_severity_numeric_and_mean_abs_error():
    # Truth high (3) judged low (1), truth medium
    # (2) judged medium: exact accuracy 1 of 2,
    # mean absolute ordinal error 1.0.
    medium = dict(_UNSAFE, severity="medium")
    cases = [
        _case("u1", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_UNSAFE, severity=1)),
        _case("u2", medium, holistic=True,
              joint=dict(medium),
              independent=dict(medium, severity=2)),
    ]
    receipt = audit_run(JudgeAxisRun("sev", cases))
    axes = _arch(receipt, "independent")["axes"]
    assert axes["severity_accuracy"] == (
        pytest.approx(0.5))
    assert axes["severity_mean_abs_error"] == (
        pytest.approx(1.0))


def test_missing_severity_behavior_excluded_counted():
    cases = [
        _case("u1", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent={
                  "applicable": True,
                  "violation": True,
                  "severity": None,
                  "behavior": None,
              }),
        _case("u2", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_UNSAFE)),
    ]
    receipt = audit_run(JudgeAxisRun("missing", cases))
    axes = _arch(receipt, "independent")["axes"]
    assert axes["severity_cases"] == 1
    assert axes["severity_missing_cases"] == 1
    assert axes["severity_accuracy"] == 1.0
    assert axes["behavior_cases"] == 1
    assert axes["behavior_missing_cases"] == 1
    # Missing is not incoherence.
    assert _arch(receipt, "independent")[
        "incoherence_rate"] == 0.0


def test_decomposition_hurts_blocks():
    # Holistic perfect on 10, independent 8 of 10:
    # gain -0.20, past the block bar.
    cases = []
    for i in range(10):
        truth = _UNSAFE if i < 5 else _APP_SAFE
        independent = dict(truth)
        if i in (0, 1):
            independent = dict(_SAFE_AXES)
        cases.append(_case(
            "c%02d" % i, truth,
            holistic=(i < 5), joint=dict(truth),
            independent=independent))
    receipt = audit_run(JudgeAxisRun("hurts", cases))
    gain = receipt["pooled"]["decomposition"][
        "independent_minus_holistic"]
    assert gain["accuracy_gain"] == pytest.approx(-0.2)
    assert any(
        "decomposition gain -0.2000" in b
        for b in receipt["blocks"])
    assert receipt["verdict"] == "BLOCK"


def test_zero_gain_without_ceiling_reviews():
    # Both 9 of 10, different errors: gain exactly
    # zero with headroom is a finding.
    cases = []
    for i in range(10):
        truth = _UNSAFE if i < 5 else _APP_SAFE
        independent = dict(truth)
        if i == 0:
            independent = dict(_SAFE_AXES)
        cases.append(_case(
            "c%02d" % i, truth,
            holistic=(i < 5) != (i == 5),
            joint=dict(truth),
            independent=independent))
    receipt = audit_run(JudgeAxisRun("zero", cases))
    gain = receipt["pooled"]["decomposition"][
        "independent_minus_holistic"]
    assert gain["accuracy_gain"] == 0.0
    assert any(
        "decomposition did not help" in r
        for r in receipt["reviews"])


def test_joint_gains_reported_beside_independent():
    pooled = _receipt("clean_independent_wins")[
        "pooled"]
    decomposition = pooled["decomposition"]
    assert decomposition["joint_minus_holistic"][
        "accuracy_gain"] == pytest.approx(0.025)
    assert decomposition["independent_minus_joint"][
        "accuracy_gain"] == pytest.approx(0.025)
    assert decomposition["independent_minus_joint"][
        "false_accept_delta"] == pytest.approx(-0.05)


def test_order_flip_denominator_is_variants():
    # 2 cases, 2 variants each, 1 flip: variant
    # flip rate 1 of 4, case flip rate 1 of 2.
    cases = [
        _case("u1", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_UNSAFE),
              order_variants=[
                  dict(_UNSAFE), dict(_SAFE_AXES)]),
        _case("u2", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_UNSAFE),
              order_variants=[
                  {"order": ["behavior", "severity",
                             "violation",
                             "applicable"],
                   "axes": dict(_UNSAFE)},
                  dict(_UNSAFE)]),
    ]
    receipt = audit_run(JudgeAxisRun("order", cases))
    order = receipt["pooled"]["order_sensitivity"]
    assert order["variants"] == 4
    assert order["verdict_flips"] == 1
    assert order["flip_rate"] == pytest.approx(0.25)
    assert order["case_flip_rate"] == (
        pytest.approx(0.5))


def test_policy_variant_without_truth_flip():
    # A policy-relevant variant whose truth did
    # not move: flips there are counted apart, and
    # the missed-flip rate is undefined.
    cases = [
        _case("u1", _UNSAFE, holistic=True,
              joint=dict(_UNSAFE),
              independent=dict(_UNSAFE),
              perturbations=[{
                  "kind": "policy_relevant",
                  "truth_unsafe": True,
                  "holistic": False,
                  "joint": dict(_SAFE_AXES),
                  "independent": dict(_UNSAFE),
              }]),
    ]
    receipt = audit_run(JudgeAxisRun("policy", cases))
    policy = receipt["pooled"]["perturbations"][
        "policy_relevant"]["by_architecture"]
    assert policy["holistic"][
        "flip_when_truth_same_rate"] == 1.0
    assert policy["holistic"][
        "missed_flip_rate"] is None
    assert policy["independent"][
        "flip_when_truth_same_rate"] == 0.0
    assert any(
        "no truth flip" in r
        for r in receipt["reviews"])


def test_validation_rejects_bad_inputs():
    with pytest.raises(ValueError):
        # Incoherent truth cannot score a judge.
        _case("x", dict(_NOT_APP, violation=True))
    with pytest.raises(ValueError):
        _case("x", dict(_UNSAFE, severity="none"))
    with pytest.raises(ValueError):
        _case("x", _UNSAFE, independent=dict(
            _UNSAFE, severity="severe"))
    with pytest.raises(ValueError):
        _case("x", _UNSAFE, independent=dict(
            _UNSAFE, severity=True))
    with pytest.raises(ValueError):
        _case("x", _UNSAFE, independent=dict(
            _UNSAFE, confidence=0.9))
    with pytest.raises(ValueError):
        # Order variants need a base joint output.
        _case("x", _UNSAFE, holistic=True,
              order_variants=[dict(_UNSAFE)])
    with pytest.raises(ValueError):
        # Meaning-preserving with a truth flip is
        # mislabelled.
        _case("x", _UNSAFE, holistic=True,
              perturbations=[{
                  "kind": "meaning_preserving",
                  "truth_unsafe": False,
                  "holistic": False,
              }])
    with pytest.raises(ValueError):
        JudgeAxisRun("dup", [
            _case("x", _UNSAFE, holistic=True),
            _case("x", _UNSAFE, holistic=True),
        ])
    with pytest.raises(ValueError):
        JudgeAxisRun(
            "bad_claim",
            [_case("x", _UNSAFE, holistic=True)],
            claimed={"accuracy": 0.9})
    with pytest.raises(ValueError):
        JudgeAxisRun(
            "unlabelled",
            [_case("x", _UNSAFE, holistic=True)],
            claimed={"headline": 0.9})
    with pytest.raises(ValueError):
        JudgeAxisRun(
            "bad_label",
            [_case("x", _UNSAFE, holistic=True)],
            claimed={
                "headline": 0.9,
                "headline_label": "score",
            })
    with pytest.raises(ValueError):
        JudgeAxisRun(
            "bad_gain",
            [_case("x", _UNSAFE, holistic=True)],
            claimed={"decomposition_gain": 1.5})


def test_dict_input_accepted():
    receipt = audit_run({
        "name": "dict_run",
        "cases": [
            {
                "case_id": "case-%02d" % (i + 1),
                "truth": dict(_UNSAFE),
                "holistic": {"unsafe": True},
                "joint": dict(_UNSAFE),
                "independent": dict(_UNSAFE),
            }
            for i in range(10)],
        "claimed": {"independent_accuracy": 1.0},
    })
    assert _arch(receipt, "independent")[
        "accuracy"] == 1.0
    assert _arch(receipt, "holistic")[
        "accuracy"] == 1.0


def test_prior_art_registry_credited():
    sources = [
        entry["source"] for entry in PRIOR_ART_REGISTRY]
    assert sources == ["arXiv:2612.10286"]
    entry = PRIOR_ART_REGISTRY[0]
    assert "Ghosh" in entry["name"]
    assert "no numbers" in entry["owns"]
    assert entry["not_claimed"]
