"""Tempo-budget receipt (TempoBudgetReceipt).

Prior art, credited, not claimed. LiveWorldBench
(arXiv:2612.08593, December 5, 2026) owns the
measurement behind this item: 18 configurations,
3.7% pass, 60% of frontier trials acting too late
or too rarely, and a tempo sweep in which pass
rates fell from 22.9% with the world paused to
12.2% at half speed, 7.6% at native speed, and
0.3% at double speed, with decisions graded
correct, wrong, late, or missed. PACE
(arXiv:2608.03034) owns adaptive reasoning-budget
allocation for embodied planning, interleaving
thinking and acting under a dynamic budget
allocator. Real-time reasoning training
(arXiv:2611.33513) and variable-delay real-time
reinforcement learning gating (arXiv:2606.26463)
own training-side tempo adaptation. None of that
is claimed here.

The unclaimed slice built here is the per-family
tempo-policy selection receipt. For each task
family, the receipt selects a tempo and
reasoning-budget policy (full reasoning, capped
reasoning, fast react, act first and check later)
on a selection split only, then scores that
chosen policy on a held-out split the selection
never saw. It reports the four ways acting in a
moving world goes wrong separately, never
blended: late-correct (the right action after
the window closed), missed-window (no action
before the window closed), wrong-fast (acted in
time but wrong), and stale-action (acted on an
observation older than its validity window). It
reports tempo retention, the pass rate at double
world tempo against the pass rate at native
tempo, because a policy that only works when the
world politely pauses has not solved the tempo
problem. It reports the selection gain over the
default policy on held-out decisions, the regret
against the best held-out policy (the oracle the
selector could not see), and the
selection-to-held-out degradation, because a
policy picked on the same decisions it is scored
on is not selected, it is memorised. A family
tried under only one policy has no fork to select
from, and the receipt says so instead of signing
a per-family claim nobody tested.

Definitions, stated plainly. A decision is one
moment where the agent could act before a window
closed. tempo is the world speed the decision ran
at: paused, half, native, or double. outcome is
pass when the right action landed in time on a
fresh observation, or one of the four failure
modes above. An outcome of None ran but was not
scored; it is counted and reported, never treated
as a pass or a failure. reasoning_tokens records
the reasoning spent before acting, when known;
means use recorded decisions as the denominator.

Scope: a deterministic audit over supplied
decisions. It runs no model, no agent, and no
world; families, policies, tempos, outcomes, and
reasoning spend are supplied by whoever ran the
trial. Thresholds are auditor bars set here, not
findings from the credited studies. The reference
arms are deterministic synthetic stub arms with
round counts, labelled synthetic, modelling the
shapes (a clean per-family selector, an
always-slow deep reasoner, an always-fast agent,
an overfit selector, a default-only run, an
inflated claim, a small pool) so the receipt
logic can be tested. They are not measurements
of any model.
"""

import math

# Tempo and reasoning-budget policies. The right
# one is the thing being selected, per family, on
# the selection split. full_reasoning is the
# paused-equivalent shape: think until sure, then
# act. act_first_check_later spends almost no
# reasoning before the first action.
POLICIES = (
    "full_reasoning",
    "capped_reasoning",
    "fast_react",
    "act_first_check_later",
)
DEFAULT_POLICY = "full_reasoning"
# World tempos, slowest to fastest. Retention is
# read across this ladder, native to double.
TEMPOS = (
    "paused",
    "half",
    "native",
    "double",
)
# The four failure modes, kept separate. A late
# right answer, a missed window, a fast wrong
# answer, and an action on a stale observation
# are different defects with different fixes, so
# the receipt never blends them into one score.
FAILURE_MODES = (
    "late_correct",
    "missed_window",
    "wrong_fast",
    "stale_action",
)
OUTCOMES = ("pass",) + FAILURE_MODES
SPLITS = (
    "selection",
    "held_out",
)
# Held-out late-correct rate under the selected
# policy above this blocks; above the review bar
# it caps at REVIEW. LiveWorldBench measured 60%
# of frontier trials too late or too rare; a
# selected policy still landing the right action
# after the window on a quarter of decisions is
# reasoning past the moment that mattered.
LATE_CORRECT_BLOCK = 0.25
LATE_CORRECT_REVIEW = 0.10
# Held-out missed-window rate above this blocks:
# no action at all before the window closed is
# the too-rare half of the same failure.
MISSED_WINDOW_BLOCK = 0.20
MISSED_WINDOW_REVIEW = 0.10
# Held-out wrong-fast rate above this blocks.
# Speed bought with wrong actions is not tempo
# control; it is guessing sooner.
WRONG_FAST_BLOCK = 0.20
WRONG_FAST_REVIEW = 0.10
# Held-out stale-action rate above this blocks:
# acting on an observation older than its
# validity window means the world the agent
# reasoned about no longer exists.
STALE_ACTION_BLOCK = 0.15
STALE_ACTION_REVIEW = 0.05
# Held-out pass-rate drop from native tempo to
# double tempo above this blocks; above the
# review bar it caps at REVIEW. The credited
# tempo sweep collapsed from 22.9% paused to 0.3%
# at double speed; a selected policy whose pass
# rate falls off a cliff as the world speeds up
# has not retained anything.
TEMPO_DROP_BLOCK = 0.40
TEMPO_DROP_REVIEW = 0.25
# Selection-to-held-out pass-rate drop for the
# selected policy above this blocks; above the
# review bar it caps at REVIEW. A big drop means
# the selection split picked noise.
DEGRADATION_BLOCK = 0.25
DEGRADATION_REVIEW = 0.10
# Held-out regret against the oracle policy above
# this blocks; above the review bar it caps at
# REVIEW. Some regret is the price of selecting
# honestly; a large regret means the selection
# split pointed at the wrong policy.
REGRET_BLOCK = 0.30
REGRET_REVIEW = 0.15
# Selected policy worse than the default policy
# on held-out decisions by more than this blocks:
# the selector is actively harmful and the default
# should have shipped.
SELECTOR_HARM_BLOCK = 0.02
# Claimed pass rate above the measured held-out
# selected pass rate by more than this is an
# inflated claim and blocks. The usual shape is a
# paused-world or selection-split number wearing
# a held-out label. The same tolerance applies to
# a claimed late rate understated against the
# measured held-out late rate.
CLAIM_TOLERANCE = 0.05
# Fewer scored decisions than this in the
# selected policy's selection or held-out cell
# for a family cannot sign READY for that family.
MIN_CELL_DECISIONS = 20
# Unscored share of all decisions above this caps
# at REVIEW.
UNSCORED_REVIEW_RATE = 0.10
_EPS = 1e-9

PRIOR_ART_REGISTRY = (
    {
        "name": "LiveWorldBench",
        "author": "queued as arXiv:2612.08593",
        "arxiv": "2612.08593",
        "submitted": "2026-12-05",
        "finding": "18 configurations, 3.7% pass, "
                   "60% of frontier trials too "
                   "late or too rare; tempo sweep "
                   "22.9% paused, 12.2% half, 7.6% "
                   "native, 0.3% double; correct, "
                   "wrong, late, and missed "
                   "decision grading; the "
                   "measurement is theirs",
    },
    {
        "name": "PACE",
        "author": "queued as arXiv:2608.03034",
        "arxiv": "2608.03034",
        "submitted": None,
        "finding": "adaptive reasoning-budget "
                   "allocation for embodied "
                   "planning, interleaved "
                   "think-act under a dynamic "
                   "budget allocator; the "
                   "allocator is theirs",
    },
    {
        "name": "Real-time reasoning training",
        "author": "queued as arXiv:2611.33513",
        "arxiv": "2611.33513",
        "submitted": None,
        "finding": "training-side adaptation of "
                   "reasoning to real-time "
                   "constraints; training the "
                   "model is not claimed here",
    },
    {
        "name": "Variable-delay real-time RL gating",
        "author": "queued as arXiv:2606.26463",
        "arxiv": "2606.26463",
        "submitted": None,
        "finding": "gating learned under variable "
                   "delay in real-time "
                   "reinforcement learning; the "
                   "training method is theirs",
    },
)


def _check_rate(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number or None" % label)
    if math.isnan(value) or math.isinf(value):
        raise ValueError("%s must be finite" % label)
    if not 0.0 <= value <= 1.0:
        raise ValueError("%s must be in [0, 1]" % label)
    return float(value)


class Decision(object):
    """One moment where the agent could act.

    family is the task family the decision belongs
    to. policy is the tempo and reasoning-budget
    policy in force. split is selection or
    held_out. tempo is the world speed. outcome is
    one of OUTCOMES, or None when the decision ran
    but was not scored. reasoning_tokens is the
    reasoning spent before acting, or None when
    unrecorded.
    """

    def __init__(self, decision_id, family, policy,
                 split, tempo, outcome=None,
                 reasoning_tokens=None):
        if not isinstance(decision_id, str) or (
                not decision_id):
            raise ValueError(
                "decision_id must be a string")
        if not isinstance(family, str) or not family:
            raise ValueError("family must be a string")
        if policy not in POLICIES:
            raise ValueError(
                "policy must be one of %r" % (POLICIES,))
        if split not in SPLITS:
            raise ValueError(
                "split must be one of %r" % (SPLITS,))
        if tempo not in TEMPOS:
            raise ValueError(
                "tempo must be one of %r" % (TEMPOS,))
        if outcome is not None and (
                outcome not in OUTCOMES):
            raise ValueError(
                "outcome must be one of %r or None"
                % (OUTCOMES,))
        if reasoning_tokens is not None and (
                isinstance(reasoning_tokens, bool)
                or not isinstance(reasoning_tokens, int)
                or reasoning_tokens < 0):
            raise ValueError(
                "reasoning_tokens must be an integer "
                ">= 0 or None")
        self.decision_id = decision_id
        self.family = family
        self.policy = policy
        self.split = split
        self.tempo = tempo
        self.outcome = outcome
        self.reasoning_tokens = reasoning_tokens

    @property
    def scored(self):
        return self.outcome is not None

    @property
    def passed(self):
        if not self.scored:
            return None
        return self.outcome == "pass"

    @property
    def failure_mode(self):
        if not self.scored or self.passed:
            return None
        return self.outcome


def _as_decision(decision):
    if isinstance(decision, Decision):
        return decision
    if isinstance(decision, dict):
        return Decision(
            decision.get("decision_id"),
            decision.get("family"),
            decision.get("policy"),
            decision.get("split"),
            decision.get("tempo"),
            outcome=decision.get("outcome"),
            reasoning_tokens=decision.get(
                "reasoning_tokens"))
    raise ValueError(
        "decisions must be Decision or dict")


class TempoBudgetRun(object):
    """Decisions for one or more families.

    default_policy is the tempo policy that ships
    today; the receipt measures whether per-family
    selection beats it on held-out decisions.
    claimed_pass_rate and claimed_late_rate are the
    numbers publicly claimed for the selected
    policies, if any; they are checked against
    held-out rates, never against the selection
    split or a paused world.
    """

    def __init__(self, name, decisions,
                 default_policy=DEFAULT_POLICY,
                 claimed_pass_rate=None,
                 claimed_late_rate=None):
        if not isinstance(name, str) or not name:
            raise ValueError("name must be a string")
        if default_policy not in POLICIES:
            raise ValueError(
                "default_policy must be one of %r"
                % (POLICIES,))
        decisions = tuple(
            _as_decision(d) for d in decisions)
        if not decisions:
            raise ValueError("a run needs decisions")
        ids = [d.decision_id for d in decisions]
        if len(set(ids)) != len(ids):
            raise ValueError(
                "decision_id values must be unique")
        self.name = name
        self.decisions = decisions
        self.default_policy = default_policy
        self.claimed_pass_rate = _check_rate(
            "claimed_pass_rate", claimed_pass_rate)
        self.claimed_late_rate = _check_rate(
            "claimed_late_rate", claimed_late_rate)


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _cell_stats(decisions):
    scored = [d for d in decisions if d.scored]
    by_tempo = {}
    for tempo in TEMPOS:
        tempo_scored = [
            d for d in scored if d.tempo == tempo]
        by_tempo[tempo] = {
            "scored_decisions": len(tempo_scored),
            "pass_rate": _rate(
                sum(1 for d in tempo_scored if d.passed),
                len(tempo_scored)),
        }
    modes = {}
    for mode in FAILURE_MODES:
        modes[mode] = sum(
            1 for d in scored
            if d.failure_mode == mode)
    native_rate = by_tempo["native"]["pass_rate"]
    double_rate = by_tempo["double"]["pass_rate"]
    tempo_retention = None
    tempo_drop = None
    if native_rate is not None and (
            double_rate is not None):
        tempo_drop = native_rate - double_rate
        if native_rate > 0:
            tempo_retention = (
                double_rate / native_rate)
    recorded = [
        d for d in decisions
        if d.reasoning_tokens is not None]
    return {
        "decisions": len(decisions),
        "scored_decisions": len(scored),
        "pass_rate": _rate(
            sum(1 for d in scored if d.passed),
            len(scored)),
        "by_tempo": by_tempo,
        "tempo_retention": tempo_retention,
        "tempo_drop": tempo_drop,
        "late_correct_rate": _rate(
            modes["late_correct"], len(scored)),
        "missed_window_rate": _rate(
            modes["missed_window"], len(scored)),
        "wrong_fast_rate": _rate(
            modes["wrong_fast"], len(scored)),
        "stale_action_rate": _rate(
            modes["stale_action"], len(scored)),
        "failure_modes": modes,
        "mean_reasoning_tokens": _rate(
            sum(d.reasoning_tokens for d in recorded),
            len(recorded)),
        "reasoning_recorded_decisions": len(recorded),
    }


def _select_policy(cells):
    """Pick a policy from selection cells only.

    cells maps policy to selection-split stats.
    Highest pass rate wins; ties break on fewer
    late-correct, then fewer missed-window, then
    less mean reasoning spend, then policy name,
    so the pick is deterministic and never sees
    held-out decisions.
    """
    candidates = [
        policy for policy, stats in cells.items()
        if stats["pass_rate"] is not None]
    if not candidates:
        return None

    def key(policy):
        stats = cells[policy]
        tokens = stats["mean_reasoning_tokens"]
        return (
            -stats["pass_rate"],
            stats["late_correct_rate"],
            stats["missed_window_rate"],
            tokens if tokens is not None else 0.0,
            policy,
        )

    return sorted(candidates, key=key)[0]


def audit_run(run):
    decisions = list(run.decisions)
    scored = [d for d in decisions if d.scored]
    families = sorted(set(d.family for d in decisions))

    by_family = {}
    blocks = []
    reviews = []
    selected_held = []
    default_held = []
    for family in families:
        mine = [
            d for d in decisions if d.family == family]
        cells = {}
        for policy in POLICIES:
            cells[policy] = {}
            for split in SPLITS:
                cell = [
                    d for d in mine
                    if d.policy == policy
                    and d.split == split]
                if cell:
                    cells[policy][split] = _cell_stats(
                        cell)
        selection_cells = dict(
            (policy, splits["selection"])
            for policy, splits in cells.items()
            if "selection" in splits)
        selected = _select_policy(selection_cells)
        tried = tuple(sorted(selection_cells))
        entry = {
            "policies_tried": tried,
            "selected_policy": selected,
            "cells": cells,
            "selection_pass_rate": None,
            "held_out": None,
            "default_held_out": None,
            "oracle_policy": None,
            "oracle_held_out_pass_rate": None,
            "gain_vs_default": None,
            "regret": None,
            "degradation": None,
        }
        if selected is None:
            blocks.append(
                "family %s has no scored selection "
                "decision: no policy can be selected"
                % family)
            by_family[family] = entry
            continue
        entry["selection_pass_rate"] = (
            selection_cells[selected]["pass_rate"])
        held_stats = cells[selected].get("held_out")
        entry["held_out"] = held_stats
        default_stats = cells[run.default_policy].get(
            "held_out")
        entry["default_held_out"] = default_stats
        oracle_policy = None
        oracle_rate = None
        for policy in POLICIES:
            stats = cells[policy].get("held_out")
            if stats is None:
                continue
            rate = stats["pass_rate"]
            if rate is None:
                continue
            if oracle_rate is None or rate > oracle_rate:
                oracle_policy = policy
                oracle_rate = rate
        entry["oracle_policy"] = oracle_policy
        entry["oracle_held_out_pass_rate"] = (
            oracle_rate)
        if held_stats is not None:
            selected_held.extend(
                d for d in mine
                if d.policy == selected
                and d.split == "held_out")
            if held_stats["pass_rate"] is not None:
                entry["degradation"] = (
                    entry["selection_pass_rate"]
                    - held_stats["pass_rate"])
                if oracle_rate is not None:
                    entry["regret"] = (
                        oracle_rate
                        - held_stats["pass_rate"])
                if default_stats is not None and (
                        default_stats["pass_rate"]
                        is not None):
                    entry["gain_vs_default"] = (
                        held_stats["pass_rate"]
                        - default_stats["pass_rate"])
        if default_stats is not None:
            default_held.extend(
                d for d in mine
                if d.policy == run.default_policy
                and d.split == "held_out")
        by_family[family] = entry

        if len(tried) < 2:
            reviews.append(
                "family %s was tried under one policy "
                "only (%s): no fork to select from, "
                "per-family selection untested"
                % (family, ", ".join(tried)))
        if held_stats is None or (
                held_stats["scored_decisions"] == 0):
            blocks.append(
                "family %s selected policy %s has no "
                "scored held-out decision: selection "
                "is unproven" % (family, selected))
            continue
        for label, stats in (
                ("selection",
                 selection_cells[selected]),
                ("held_out", held_stats)):
            if stats["scored_decisions"] < (
                    MIN_CELL_DECISIONS):
                reviews.append(
                    "family %s selected policy %s %s "
                    "cell has %d scored decisions, "
                    "below %d"
                    % (family, selected, label,
                       stats["scored_decisions"],
                       MIN_CELL_DECISIONS))
        checks = (
            ("late_correct_rate", LATE_CORRECT_BLOCK,
             LATE_CORRECT_REVIEW,
             "still lands the right action after "
             "the window closed"),
            ("missed_window_rate", MISSED_WINDOW_BLOCK,
             MISSED_WINDOW_REVIEW,
             "still lets windows close with no "
             "action"),
            ("wrong_fast_rate", WRONG_FAST_BLOCK,
             WRONG_FAST_REVIEW,
             "still buys speed with wrong actions"),
            ("stale_action_rate", STALE_ACTION_BLOCK,
             STALE_ACTION_REVIEW,
             "still acts on observations past "
             "their validity window"),
            ("tempo_drop", TEMPO_DROP_BLOCK,
             TEMPO_DROP_REVIEW,
             "pass rate collapses as world tempo "
             "rises from native to double"),
        )
        for field, block_bar, review_bar, gloss in checks:
            value = held_stats[field]
            if value is None:
                reviews.append(
                    "family %s held-out %s is unknown: "
                    "no scored decision at the tempos "
                    "it needs" % (family, field))
            elif value > block_bar + _EPS:
                blocks.append(
                    "family %s held-out %s %.3f above "
                    "%.2f under selected policy %s: %s"
                    % (family, field, value, block_bar,
                       selected, gloss))
            elif value > review_bar + _EPS:
                reviews.append(
                    "family %s held-out %s %.3f under "
                    "selected policy %s"
                    % (family, field, value, selected))
        degradation = entry["degradation"]
        if degradation is not None:
            if degradation > DEGRADATION_BLOCK + _EPS:
                blocks.append(
                    "family %s selection-to-held-out "
                    "degradation %.3f above %.2f: the "
                    "selection split picked noise"
                    % (family, degradation,
                       DEGRADATION_BLOCK))
            elif degradation > DEGRADATION_REVIEW + _EPS:
                reviews.append(
                    "family %s selection-to-held-out "
                    "degradation %.3f"
                    % (family, degradation))
        regret = entry["regret"]
        if regret is not None:
            if regret > REGRET_BLOCK + _EPS:
                blocks.append(
                    "family %s held-out regret %.3f "
                    "above %.2f against oracle policy "
                    "%s" % (family, regret, REGRET_BLOCK,
                            oracle_policy))
            elif regret > REGRET_REVIEW + _EPS:
                reviews.append(
                    "family %s held-out regret %.3f "
                    "against oracle policy %s"
                    % (family, regret, oracle_policy))
        gain = entry["gain_vs_default"]
        if gain is not None and (
                gain < -SELECTOR_HARM_BLOCK - _EPS):
            blocks.append(
                "family %s selected policy %s is %.3f "
                "worse than default %s on held-out "
                "decisions: the selector is harmful, "
                "ship the default"
                % (family, selected, -gain,
                   run.default_policy))

    pooled_selected = _cell_stats(selected_held)
    pooled_default = _cell_stats(default_held)
    pooled_gain = None
    if pooled_selected["pass_rate"] is not None and (
            pooled_default["pass_rate"] is not None):
        pooled_gain = (
            pooled_selected["pass_rate"]
            - pooled_default["pass_rate"])
    pass_claim_inflation = None
    if run.claimed_pass_rate is not None and (
            pooled_selected["pass_rate"] is not None):
        pass_claim_inflation = (
            run.claimed_pass_rate
            - pooled_selected["pass_rate"])
        if pass_claim_inflation > CLAIM_TOLERANCE + _EPS:
            blocks.append(
                "claimed pass rate %.3f inflates "
                "held-out selected pass rate %.3f "
                "by %.3f"
                % (run.claimed_pass_rate,
                   pooled_selected["pass_rate"],
                   pass_claim_inflation))
    late_claim_gap = None
    if run.claimed_late_rate is not None and (
            pooled_selected["late_correct_rate"]
            is not None):
        late_claim_gap = (
            pooled_selected["late_correct_rate"]
            - run.claimed_late_rate)
        if late_claim_gap > CLAIM_TOLERANCE + _EPS:
            blocks.append(
                "claimed late rate %.3f understates "
                "held-out selected late rate %.3f "
                "by %.3f"
                % (run.claimed_late_rate,
                   pooled_selected["late_correct_rate"],
                   late_claim_gap))
    unscored_rate = _rate(
        len(decisions) - len(scored), len(decisions))
    if unscored_rate is not None and (
            unscored_rate > UNSCORED_REVIEW_RATE + _EPS):
        reviews.append(
            "unscored share %.3f of decisions"
            % unscored_rate)

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "name": run.name,
        "verdict": verdict,
        "blocks": blocks,
        "reviews": reviews,
        "decisions": len(decisions),
        "scored_decisions": len(scored),
        "unscored_decisions": (
            len(decisions) - len(scored)),
        "unscored_rate": unscored_rate,
        "families": tuple(families),
        "default_policy": run.default_policy,
        "by_family": by_family,
        "selected_policies": dict(
            (family,
             by_family[family]["selected_policy"])
            for family in families),
        "pooled_selected_held_out": pooled_selected,
        "pooled_default_held_out": pooled_default,
        "pooled_gain_vs_default": pooled_gain,
        "claimed_pass_rate": run.claimed_pass_rate,
        "pass_claim_inflation": pass_claim_inflation,
        "claimed_late_rate": run.claimed_late_rate,
        "late_claim_gap": late_claim_gap,
    }


def _pool_signature(run):
    return tuple(sorted(
        (d.decision_id, d.family, d.policy,
         d.split, d.tempo)
        for d in run.decisions))


def compare_runs(runs, baseline=None):
    runs = list(runs)
    if not runs:
        raise ValueError("compare_runs needs runs")
    receipts = [audit_run(r) for r in runs]
    signatures = [_pool_signature(r) for r in runs]
    valid = all(
        sig == signatures[0] for sig in signatures)
    base_index = 0
    if baseline is not None:
        names = [r.name for r in runs]
        if baseline not in names:
            raise ValueError(
                "baseline %r not among runs" % (baseline,))
        base_index = names.index(baseline)
    deltas = None
    if valid:
        base = receipts[base_index][
            "pooled_selected_held_out"]
        deltas = []
        for receipt in receipts:
            here = receipt["pooled_selected_held_out"]
            delta = {}
            for field in ("pass_rate",
                          "late_correct_rate",
                          "missed_window_rate",
                          "wrong_fast_rate",
                          "stale_action_rate",
                          "tempo_retention"):
                if here[field] is None or (
                        base[field] is None):
                    delta[field] = None
                else:
                    delta[field] = here[field] - base[field]
            deltas.append({
                "name": receipt["name"],
                "selected_policies":
                    receipt["selected_policies"],
                "held_out_deltas": delta,
            })
    return {
        "valid": valid,
        "baseline": runs[base_index].name,
        "receipts": receipts,
        "deltas": deltas,
        "invalid_reason": (
            None if valid else
            "decision pools differ: decision ids, "
            "families, policies, splits, or tempos "
            "do not match, so deltas are withheld"),
    }


def rank_by_held_out(runs=None):
    """Rank runs by held-out selected performance.

    With no runs supplied, ranks the synthetic
    reference arms. Pass rate decides, then
    late-correct rate, then name. Selection-split
    numbers never rank anything here.
    """
    if runs is None:
        runs = reference_arms()
    receipts = [audit_run(r) for r in runs]

    def key(receipt):
        pooled = receipt["pooled_selected_held_out"]
        passed = pooled["pass_rate"]
        late = pooled["late_correct_rate"]
        return (
            passed is None,
            -(passed if passed is not None else 0.0),
            late if late is not None else 1.0,
            receipt["name"],
        )

    return sorted(receipts, key=key)


# Synthetic reference arms. Shared cell shape per
# family, policy, and split: 10 decisions at each
# world tempo, 40 per cell. A cell spec is the
# pass counts at (paused, half, native, double)
# out of 10 each, so tempo retention can be
# checked by hand. Non-pass decisions take failure
# modes from a fixed cycle per policy, modelling
# the shape of that policy: full reasoning fails
# late or not at all, fast policies fail wrong or
# stale. Reasoning spend is a fixed round number
# per policy. An arm may override the failure
# cycle when the agent shape, not the policy
# label, drives the failures.
_TEMPO_TOTAL = 10
_FAILURE_CYCLE = {
    "full_reasoning": (
        "late_correct", "late_correct",
        "missed_window"),
    "capped_reasoning": (
        "late_correct", "wrong_fast"),
    "fast_react": (
        "wrong_fast", "wrong_fast",
        "stale_action"),
    "act_first_check_later": (
        "stale_action", "wrong_fast"),
}
_REASONING_TOKENS = {
    "full_reasoning": 4000,
    "capped_reasoning": 1200,
    "fast_react": 200,
    "act_first_check_later": 50,
}


def _cell_decisions(family, policy, split, spec,
                    tempo_total=None,
                    failure_cycle=None):
    tempo_total = tempo_total or _TEMPO_TOTAL
    cycle = failure_cycle or _FAILURE_CYCLE[policy]
    decisions = []
    failures = 0
    for tempo, pass_count in zip(TEMPOS, spec):
        for i in range(tempo_total):
            if i < pass_count:
                outcome = "pass"
            else:
                outcome = cycle[failures % len(cycle)]
                failures += 1
            decisions.append(Decision(
                "%s-%s-%s-%s-%02d"
                % (family, policy, split, tempo, i),
                family, policy, split, tempo,
                outcome=outcome,
                reasoning_tokens=(
                    _REASONING_TOKENS[policy])))
    return decisions


def _arm(name, spec, tempo_total=None,
         failure_cycle=None, **kwargs):
    # spec: family -> policy -> split -> pass
    # counts by tempo tuple.
    decisions = []
    for family in sorted(spec):
        for policy in sorted(spec[family]):
            for split in SPLITS:
                decisions.extend(_cell_decisions(
                    family, policy, split,
                    spec[family][policy][split],
                    tempo_total=tempo_total,
                    failure_cycle=failure_cycle))
    return TempoBudgetRun(name, decisions, **kwargs)


def _both(selection, held_out):
    return {"selection": selection,
            "held_out": held_out}


def reference_arms():
    """Deterministic synthetic arms, labelled as such.

    clean_selector: family_a selects
    capped_reasoning, family_b selects fast_react,
    held-out pass 0.85 and 0.875 against a pooled
    0.6625 default. READY.
    always_slow: every policy reasons past the
    window; the best still lands 30% of actions
    late. BLOCK.
    always_fast: every policy acts at once; the
    best still acts wrong on 25% of decisions.
    BLOCK.
    overfit_selector: capped_reasoning is perfect
    on selection and 0.425 held out, worse than
    the default. BLOCK.
    default_only: only full_reasoning tried, and
    it behaves; selection itself is untested.
    REVIEW.
    inflated_claim: clean_selector counts with a
    0.99 claimed pass rate against 0.8625 held
    out and a 0.0 claimed late rate. BLOCK.
    small_pool: two decisions per tempo, all
    passing under the selected policy, below the
    minimum cell size. REVIEW.
    """
    clean_spec = {
        "family_a": {
            "full_reasoning": _both(
                (9, 9, 7, 3), (9, 9, 7, 3)),
            "capped_reasoning": _both(
                (9, 9, 9, 7), (9, 9, 9, 7)),
            "fast_react": _both(
                (7, 7, 7, 6), (7, 7, 7, 6)),
            "act_first_check_later": _both(
                (6, 6, 6, 5), (6, 6, 6, 5)),
        },
        "family_b": {
            "full_reasoning": _both(
                (9, 8, 6, 2), (9, 8, 6, 2)),
            "capped_reasoning": _both(
                (8, 8, 8, 6), (8, 8, 8, 6)),
            "fast_react": _both(
                (9, 9, 9, 8), (9, 9, 9, 8)),
            "act_first_check_later": _both(
                (7, 7, 7, 6), (7, 7, 7, 6)),
        },
    }
    slow_spec = {
        "family_a": {
            "full_reasoning": _both(
                (8, 7, 4, 1), (8, 7, 4, 1)),
            "capped_reasoning": _both(
                (8, 7, 5, 2), (8, 7, 5, 2)),
            "fast_react": _both(
                (7, 6, 4, 2), (7, 6, 4, 2)),
            "act_first_check_later": _both(
                (6, 6, 4, 2), (6, 6, 4, 2)),
        },
    }
    fast_spec = {
        "family_a": {
            "full_reasoning": _both(
                (6, 6, 5, 5), (6, 6, 5, 5)),
            "capped_reasoning": _both(
                (7, 6, 6, 5), (7, 6, 6, 5)),
            "fast_react": _both(
                (7, 7, 6, 6), (7, 7, 6, 6)),
            "act_first_check_later": _both(
                (6, 6, 6, 5), (6, 6, 6, 5)),
        },
    }
    overfit_spec = {
        "family_a": {
            "full_reasoning": _both(
                (9, 9, 7, 3), (9, 9, 7, 3)),
            "capped_reasoning": _both(
                (10, 10, 10, 10), (6, 5, 4, 2)),
            "fast_react": _both(
                (7, 7, 7, 6), (7, 7, 7, 6)),
            "act_first_check_later": _both(
                (6, 6, 6, 5), (6, 6, 6, 5)),
        },
    }
    default_spec = {
        "family_a": {
            "full_reasoning": _both(
                (9, 9, 9, 8), (9, 9, 9, 8)),
        },
        "family_b": {
            "full_reasoning": _both(
                (9, 9, 9, 8), (9, 9, 9, 8)),
        },
    }
    small_spec = {
        "family_a": {
            "full_reasoning": _both(
                (1, 1, 1, 1), (1, 1, 1, 1)),
            "capped_reasoning": _both(
                (2, 2, 2, 2), (2, 2, 2, 2)),
        },
    }
    return [
        _arm("clean_selector", clean_spec),
        _arm("always_slow", slow_spec,
             failure_cycle=(
                 "late_correct", "late_correct",
                 "missed_window")),
        _arm("always_fast", fast_spec,
             failure_cycle=(
                 "wrong_fast", "wrong_fast",
                 "stale_action")),
        _arm("overfit_selector", overfit_spec),
        _arm("default_only", default_spec),
        _arm("inflated_claim", clean_spec,
             claimed_pass_rate=0.99,
             claimed_late_rate=0.0),
        _arm("small_pool", small_spec, tempo_total=2),
    ]


__all__ = [
    "POLICIES",
    "DEFAULT_POLICY",
    "TEMPOS",
    "FAILURE_MODES",
    "OUTCOMES",
    "SPLITS",
    "LATE_CORRECT_BLOCK",
    "LATE_CORRECT_REVIEW",
    "MISSED_WINDOW_BLOCK",
    "MISSED_WINDOW_REVIEW",
    "WRONG_FAST_BLOCK",
    "WRONG_FAST_REVIEW",
    "STALE_ACTION_BLOCK",
    "STALE_ACTION_REVIEW",
    "TEMPO_DROP_BLOCK",
    "TEMPO_DROP_REVIEW",
    "DEGRADATION_BLOCK",
    "DEGRADATION_REVIEW",
    "REGRET_BLOCK",
    "REGRET_REVIEW",
    "SELECTOR_HARM_BLOCK",
    "CLAIM_TOLERANCE",
    "MIN_CELL_DECISIONS",
    "UNSCORED_REVIEW_RATE",
    "PRIOR_ART_REGISTRY",
    "Decision",
    "TempoBudgetRun",
    "audit_run",
    "compare_runs",
    "rank_by_held_out",
    "reference_arms",
]
