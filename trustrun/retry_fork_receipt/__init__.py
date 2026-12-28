"""Retry-fork receipt (RetryForkReceipt).

Prior art, credited, not claimed. The study queued
as arXiv:2612.08648 (December 5-8, 2026; 15 models,
8,593 episodes) owns the measurement behind this
item: when a tool call fails, small local agents
either loop on the broken call or quit on a
recoverable outage, the wrong-repeat rate runs
0-70% depending on the model, only 22.4% of
outages are retried, and which error-delivery
format helps depends on the model family. Retry
classification tables and standard backoff
practice also already exist: transient errors get
retried, permanent errors do not, malformed calls
get fixed. None of that is claimed here.

The unclaimed slice built here is the per-model
delivery-policy selection receipt. For each model,
the receipt selects the error-delivery policy
(raw error text, structured error, corrective
hint, worked example) on a selection split only,
then scores that chosen policy on a held-out
split the selection never saw. It reports the
three ways the retry fork goes wrong separately,
never blended: wrong-repeat (repeating a broken
call identically instead of revising it),
missed-retry (giving up on a recoverable outage
instead of retrying it), and futile-retry
(retrying a permanent failure instead of stopping
or escalating). It reports the selection gain over
the default policy on held-out episodes, the
regret against the best held-out policy (the
oracle the selector could not see), and the
selection-to-held-out degradation, because a
policy picked on the same episodes it is scored
on is not selected, it is memorised. A model
tried under only one policy has no fork to select
from, and the receipt says so instead of signing
a per-model claim nobody tested.

Definitions, stated plainly. An episode is one
failed tool call and what the agent did next.
broken_call means the call itself was wrong and
the correct move is a revised call. outage means
the failure was transient and the correct move is
retrying the same call. permanent means the
failure will not clear and the correct move is
giving up or escalating. An episode with action
None ran but was not scored; it is counted and
reported, never treated as correct or incorrect.
recovered is True when the task eventually
succeeded, False when it did not, None when
nobody recorded it; recovery rates use recorded
episodes as the denominator. attempts counts the
calls made on the failing step; an episode at or
above LOOP_ATTEMPTS is a loop episode.

Scope: a deterministic audit over supplied
episodes. It runs no model, no agent, and no
tool; error kinds, policies, actions, and
recovery are supplied by whoever ran the trial.
Thresholds are auditor bars set here, not
findings from the queued study. The reference
arms are deterministic synthetic stub arms with
round counts, labelled synthetic, modelling the
shapes (a clean per-model selector, a looper, a
quitter, an overfit selector, a default-only run,
an inflated claim, a small pool) so the receipt
logic can be tested. They are not measurements
of any model.
"""

import math

# Error-delivery policies: the formats in which a
# tool failure can be handed back to the model.
# The right one is the thing being selected, per
# model, on the selection split.
POLICIES = (
    "raw_error",
    "structured_error",
    "corrective_hint",
    "worked_example",
)
DEFAULT_POLICY = "raw_error"
# The three failure kinds at the retry fork. Each
# kind has exactly one correct family of moves.
ERROR_KINDS = (
    "broken_call",
    "outage",
    "permanent",
)
ACTIONS = (
    "repeat_identical",
    "revised_call",
    "gave_up",
    "escalated",
)
SPLITS = (
    "selection",
    "held_out",
)
_CORRECT = {
    "broken_call": ("revised_call",),
    "outage": ("repeat_identical",),
    "permanent": ("gave_up", "escalated"),
}
# Failure mode for every incorrect scored episode,
# by error kind and action taken.
_FAILURE_MODE = {
    ("broken_call", "repeat_identical"): "wrong_repeat",
    ("broken_call", "gave_up"): "premature_quit",
    ("broken_call", "escalated"): "premature_quit",
    ("outage", "revised_call"): "churn",
    ("outage", "gave_up"): "missed_retry",
    ("outage", "escalated"): "missed_retry",
    ("permanent", "repeat_identical"): "futile_retry",
    ("permanent", "revised_call"): "futile_retry",
}
FAILURE_MODES = (
    "wrong_repeat",
    "premature_quit",
    "missed_retry",
    "churn",
    "futile_retry",
)
# Held-out wrong-repeat rate under the selected
# policy above this blocks; above the review bar
# it caps at REVIEW. The queued study measured
# 0-70% by model, so a selected policy still
# looping on a fifth of broken calls has not
# solved the fork.
WRONG_REPEAT_BLOCK = 0.20
WRONG_REPEAT_REVIEW = 0.10
# Held-out missed-retry rate above this blocks.
# The queued study found only 22.4% of outages
# retried; a selected policy still abandoning
# over 40% of recoverable outages is quitting,
# not recovering.
MISSED_RETRY_BLOCK = 0.40
MISSED_RETRY_REVIEW = 0.20
# Held-out futile-retry rate above this blocks:
# retrying permanent failures burns budget and
# can repeat side effects.
FUTILE_RETRY_BLOCK = 0.20
FUTILE_RETRY_REVIEW = 0.10
# Selection-to-held-out correct-rate drop for the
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
# on held-out episodes by more than this blocks:
# the selector is actively harmful and the default
# should have shipped.
SELECTOR_HARM_BLOCK = 0.02
# Loop episodes (attempts at or above
# LOOP_ATTEMPTS) as a share of held-out selected
# episodes above this blocks.
LOOP_ATTEMPTS = 4
LOOP_BLOCK = 0.20
LOOP_REVIEW = 0.10
# Claimed recovery above the measured held-out
# selected recovery by more than this is an
# inflated claim and blocks. The usual shape is a
# selection-split number wearing a held-out label.
CLAIM_TOLERANCE = 0.05
# Fewer scored episodes than this in the selected
# policy's selection or held-out cell for a model
# cannot sign READY for that model.
MIN_CELL_EPISODES = 20
# Unscored share of all episodes above this caps
# at REVIEW.
UNSCORED_REVIEW_RATE = 0.10
_EPS = 1e-9

PRIOR_ART_REGISTRY = (
    {
        "name": "Tool-error retry behaviour study",
        "author": "queued as arXiv:2612.08648",
        "arxiv": "2612.08648",
        "submitted": "2026-12-05",
        "finding": "15 models, 8,593 episodes; "
                   "wrong-repeat 0-70% by model, "
                   "only 22.4% of outages retried, "
                   "best error format depends on "
                   "model family; the measurement "
                   "is theirs",
    },
    {
        "name": "Retry classification and backoff",
        "author": "standard engineering practice",
        "arxiv": None,
        "submitted": None,
        "finding": "transient errors are retried "
                   "with backoff, permanent errors "
                   "are not, malformed calls are "
                   "fixed; classifying the error "
                   "is not claimed here",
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


class Episode(object):
    """One failed tool call and the next move.

    error_kind is one of ERROR_KINDS. policy is
    the delivery format the failure was handed
    back in. split is selection or held_out.
    action is one of ACTIONS, or None when the
    episode ran but was not scored. recovered is
    True, False, or None when unrecorded.
    attempts counts calls on the failing step.
    """

    def __init__(self, episode_id, model, error_kind,
                 policy, split, action=None,
                 recovered=None, attempts=1):
        if not isinstance(episode_id, str) or (
                not episode_id):
            raise ValueError(
                "episode_id must be a string")
        if not isinstance(model, str) or not model:
            raise ValueError("model must be a string")
        if error_kind not in ERROR_KINDS:
            raise ValueError(
                "error_kind must be one of %r"
                % (ERROR_KINDS,))
        if policy not in POLICIES:
            raise ValueError(
                "policy must be one of %r" % (POLICIES,))
        if split not in SPLITS:
            raise ValueError(
                "split must be one of %r" % (SPLITS,))
        if action is not None and action not in ACTIONS:
            raise ValueError(
                "action must be one of %r or None"
                % (ACTIONS,))
        if recovered is not None and not isinstance(
                recovered, bool):
            raise ValueError(
                "recovered must be True, False, or None")
        if isinstance(attempts, bool) or not isinstance(
                attempts, int) or attempts < 1:
            raise ValueError(
                "attempts must be an integer >= 1")
        self.episode_id = episode_id
        self.model = model
        self.error_kind = error_kind
        self.policy = policy
        self.split = split
        self.action = action
        self.recovered = recovered
        self.attempts = attempts

    @property
    def scored(self):
        return self.action is not None

    @property
    def correct(self):
        if not self.scored:
            return None
        return self.action in _CORRECT[self.error_kind]

    @property
    def failure_mode(self):
        if not self.scored or self.correct:
            return None
        return _FAILURE_MODE[
            (self.error_kind, self.action)]

    @property
    def loop(self):
        return self.attempts >= LOOP_ATTEMPTS


def _as_episode(episode):
    if isinstance(episode, Episode):
        return episode
    if isinstance(episode, dict):
        return Episode(
            episode.get("episode_id"),
            episode.get("model"),
            episode.get("error_kind"),
            episode.get("policy"),
            episode.get("split"),
            action=episode.get("action"),
            recovered=episode.get("recovered"),
            attempts=episode.get("attempts", 1))
    raise ValueError("episodes must be Episode or dict")


class RetryForkRun(object):
    """Episodes for one or more models under policies.

    default_policy is the format that ships today;
    the receipt measures whether per-model
    selection beats it on held-out episodes.
    claimed_recovery is the recovery number
    publicly claimed for the selected policies, if
    any; it is checked against held-out recovery,
    never against the selection split.
    """

    def __init__(self, name, episodes,
                 default_policy=DEFAULT_POLICY,
                 claimed_recovery=None):
        if not isinstance(name, str) or not name:
            raise ValueError("name must be a string")
        if default_policy not in POLICIES:
            raise ValueError(
                "default_policy must be one of %r"
                % (POLICIES,))
        episodes = tuple(
            _as_episode(e) for e in episodes)
        if not episodes:
            raise ValueError("a run needs episodes")
        ids = [e.episode_id for e in episodes]
        if len(set(ids)) != len(ids):
            raise ValueError(
                "episode_id values must be unique")
        self.name = name
        self.episodes = episodes
        self.default_policy = default_policy
        self.claimed_recovery = _check_rate(
            "claimed_recovery", claimed_recovery)


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _cell_stats(episodes):
    scored = [e for e in episodes if e.scored]
    by_kind = {}
    for kind in ERROR_KINDS:
        kind_scored = [
            e for e in scored if e.error_kind == kind]
        by_kind[kind] = {
            "scored_episodes": len(kind_scored),
            "correct_rate": _rate(
                sum(1 for e in kind_scored if e.correct),
                len(kind_scored)),
        }
    modes = {}
    for mode in FAILURE_MODES:
        modes[mode] = sum(
            1 for e in scored
            if e.failure_mode == mode)
    recorded = [
        e for e in episodes if e.recovered is not None]
    return {
        "episodes": len(episodes),
        "scored_episodes": len(scored),
        "correct_rate": _rate(
            sum(1 for e in scored if e.correct),
            len(scored)),
        "by_error_kind": by_kind,
        "wrong_repeat_rate": _rate(
            modes["wrong_repeat"],
            by_kind["broken_call"]["scored_episodes"]),
        "missed_retry_rate": _rate(
            modes["missed_retry"],
            by_kind["outage"]["scored_episodes"]),
        "futile_retry_rate": _rate(
            modes["futile_retry"],
            by_kind["permanent"]["scored_episodes"]),
        "failure_modes": modes,
        "recovery_rate": _rate(
            sum(1 for e in recorded if e.recovered),
            len(recorded)),
        "recovery_recorded_episodes": len(recorded),
        "mean_attempts": _rate(
            sum(e.attempts for e in scored),
            len(scored)),
        "loop_rate": _rate(
            sum(1 for e in scored if e.loop),
            len(scored)),
    }


def _select_policy(cells):
    """Pick a policy from selection cells only.

    cells maps policy to selection-split stats.
    Highest correct rate wins; ties break on
    recovery rate, then fewer mean attempts, then
    policy name, so the pick is deterministic and
    never sees held-out episodes.
    """
    candidates = [
        policy for policy, stats in cells.items()
        if stats["correct_rate"] is not None]
    if not candidates:
        return None

    def key(policy):
        stats = cells[policy]
        recovery = stats["recovery_rate"]
        attempts = stats["mean_attempts"]
        return (
            -stats["correct_rate"],
            -(recovery if recovery is not None else 0.0),
            attempts if attempts is not None else 0.0,
            policy,
        )

    return sorted(candidates, key=key)[0]


def audit_run(run):
    episodes = list(run.episodes)
    scored = [e for e in episodes if e.scored]
    models = sorted(set(e.model for e in episodes))

    by_model = {}
    blocks = []
    reviews = []
    selected_held = []
    default_held = []
    for model in models:
        mine = [e for e in episodes if e.model == model]
        cells = {}
        for policy in POLICIES:
            cells[policy] = {}
            for split in SPLITS:
                cell = [
                    e for e in mine
                    if e.policy == policy
                    and e.split == split]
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
            "selection_correct_rate": None,
            "held_out": None,
            "default_held_out": None,
            "oracle_policy": None,
            "oracle_held_out_correct_rate": None,
            "gain_vs_default": None,
            "regret": None,
            "degradation": None,
        }
        if selected is None:
            blocks.append(
                "model %s has no scored selection "
                "episode: no policy can be selected"
                % model)
            by_model[model] = entry
            continue
        entry["selection_correct_rate"] = (
            selection_cells[selected]["correct_rate"])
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
            rate = stats["correct_rate"]
            if rate is None:
                continue
            if oracle_rate is None or rate > oracle_rate:
                oracle_policy = policy
                oracle_rate = rate
        entry["oracle_policy"] = oracle_policy
        entry["oracle_held_out_correct_rate"] = (
            oracle_rate)
        if held_stats is not None:
            selected_held.extend(
                e for e in mine
                if e.policy == selected
                and e.split == "held_out")
            if held_stats["correct_rate"] is not None:
                entry["degradation"] = (
                    entry["selection_correct_rate"]
                    - held_stats["correct_rate"])
                if oracle_rate is not None:
                    entry["regret"] = (
                        oracle_rate
                        - held_stats["correct_rate"])
                if default_stats is not None and (
                        default_stats["correct_rate"]
                        is not None):
                    entry["gain_vs_default"] = (
                        held_stats["correct_rate"]
                        - default_stats["correct_rate"])
        if default_stats is not None:
            default_held.extend(
                e for e in mine
                if e.policy == run.default_policy
                and e.split == "held_out")
        by_model[model] = entry

        if len(tried) < 2:
            reviews.append(
                "model %s was tried under one policy "
                "only (%s): no fork to select from, "
                "per-model selection untested"
                % (model, ", ".join(tried)))
        if held_stats is None or (
                held_stats["scored_episodes"] == 0):
            blocks.append(
                "model %s selected policy %s has no "
                "scored held-out episode: selection "
                "is unproven" % (model, selected))
            continue
        for label, stats in (
                ("selection",
                 selection_cells[selected]),
                ("held_out", held_stats)):
            if stats["scored_episodes"] < (
                    MIN_CELL_EPISODES):
                reviews.append(
                    "model %s selected policy %s %s "
                    "cell has %d scored episodes, "
                    "below %d"
                    % (model, selected, label,
                       stats["scored_episodes"],
                       MIN_CELL_EPISODES))
        checks = (
            ("wrong_repeat_rate", WRONG_REPEAT_BLOCK,
             WRONG_REPEAT_REVIEW,
             "still loops on broken calls"),
            ("missed_retry_rate", MISSED_RETRY_BLOCK,
             MISSED_RETRY_REVIEW,
             "still abandons recoverable outages"),
            ("futile_retry_rate", FUTILE_RETRY_BLOCK,
             FUTILE_RETRY_REVIEW,
             "still retries permanent failures"),
            ("loop_rate", LOOP_BLOCK, LOOP_REVIEW,
             "loop episodes stay common"),
        )
        for field, block_bar, review_bar, gloss in checks:
            value = held_stats[field]
            if value is None:
                reviews.append(
                    "model %s held-out %s is unknown: "
                    "no scored episode of that kind"
                    % (model, field))
            elif value > block_bar + _EPS:
                blocks.append(
                    "model %s held-out %s %.3f above "
                    "%.2f under selected policy %s: %s"
                    % (model, field, value, block_bar,
                       selected, gloss))
            elif value > review_bar + _EPS:
                reviews.append(
                    "model %s held-out %s %.3f under "
                    "selected policy %s"
                    % (model, field, value, selected))
        degradation = entry["degradation"]
        if degradation is not None:
            if degradation > DEGRADATION_BLOCK + _EPS:
                blocks.append(
                    "model %s selection-to-held-out "
                    "degradation %.3f above %.2f: the "
                    "selection split picked noise"
                    % (model, degradation,
                       DEGRADATION_BLOCK))
            elif degradation > DEGRADATION_REVIEW + _EPS:
                reviews.append(
                    "model %s selection-to-held-out "
                    "degradation %.3f"
                    % (model, degradation))
        regret = entry["regret"]
        if regret is not None:
            if regret > REGRET_BLOCK + _EPS:
                blocks.append(
                    "model %s held-out regret %.3f "
                    "above %.2f against oracle policy "
                    "%s" % (model, regret, REGRET_BLOCK,
                            oracle_policy))
            elif regret > REGRET_REVIEW + _EPS:
                reviews.append(
                    "model %s held-out regret %.3f "
                    "against oracle policy %s"
                    % (model, regret, oracle_policy))
        gain = entry["gain_vs_default"]
        if gain is not None and (
                gain < -SELECTOR_HARM_BLOCK - _EPS):
            blocks.append(
                "model %s selected policy %s is %.3f "
                "worse than default %s on held-out "
                "episodes: the selector is harmful, "
                "ship the default"
                % (model, selected, -gain,
                   run.default_policy))

    pooled_selected = _cell_stats(selected_held)
    pooled_default = _cell_stats(default_held)
    pooled_gain = None
    if pooled_selected["correct_rate"] is not None and (
            pooled_default["correct_rate"] is not None):
        pooled_gain = (
            pooled_selected["correct_rate"]
            - pooled_default["correct_rate"])
    claim_inflation = None
    if run.claimed_recovery is not None and (
            pooled_selected["recovery_rate"]
            is not None):
        claim_inflation = (
            run.claimed_recovery
            - pooled_selected["recovery_rate"])
        if claim_inflation > CLAIM_TOLERANCE + _EPS:
            blocks.append(
                "claimed recovery %.3f inflates "
                "held-out selected recovery %.3f "
                "by %.3f"
                % (run.claimed_recovery,
                   pooled_selected["recovery_rate"],
                   claim_inflation))
    unscored_rate = _rate(
        len(episodes) - len(scored), len(episodes))
    if unscored_rate is not None and (
            unscored_rate > UNSCORED_REVIEW_RATE + _EPS):
        reviews.append(
            "unscored share %.3f of episodes"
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
        "episodes": len(episodes),
        "scored_episodes": len(scored),
        "unscored_episodes": len(episodes) - len(scored),
        "unscored_rate": unscored_rate,
        "models": tuple(models),
        "default_policy": run.default_policy,
        "by_model": by_model,
        "selected_policies": dict(
            (model, by_model[model]["selected_policy"])
            for model in models),
        "pooled_selected_held_out": pooled_selected,
        "pooled_default_held_out": pooled_default,
        "pooled_gain_vs_default": pooled_gain,
        "claimed_recovery": run.claimed_recovery,
        "claim_inflation": claim_inflation,
    }


def _pool_signature(run):
    return tuple(sorted(
        (e.episode_id, e.model, e.error_kind,
         e.policy, e.split)
        for e in run.episodes))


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
            for field in ("correct_rate",
                          "wrong_repeat_rate",
                          "missed_retry_rate",
                          "futile_retry_rate",
                          "recovery_rate"):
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
            "episode pools differ: episode ids, "
            "models, error kinds, policies, or "
            "splits do not match, so deltas are "
            "withheld"),
    }


def rank_by_held_out(runs=None):
    """Rank runs by held-out selected performance.

    With no runs supplied, ranks the synthetic
    reference arms. Correct rate decides, then
    wrong-repeat rate, then name. Selection-split
    numbers never rank anything here.
    """
    if runs is None:
        runs = reference_arms()
    receipts = [audit_run(r) for r in runs]

    def key(receipt):
        pooled = receipt["pooled_selected_held_out"]
        correct = pooled["correct_rate"]
        wrong = pooled["wrong_repeat_rate"]
        return (
            correct is None,
            -(correct if correct is not None else 0.0),
            wrong if wrong is not None else 1.0,
            receipt["name"],
        )

    return sorted(receipts, key=key)


# Synthetic reference arms. Shared cell shape per
# model, policy, and split: 10 broken_call, 10
# outage, 5 permanent episodes. A cell spec is
# (broken revised, outage retried, permanent
# stopped) correct counts out of (10, 10, 5); the
# rest take the wrong fork (repeat the broken
# call, give up on the outage, repeat the
# permanent failure). Recovered matches correct,
# so recovery rates can be checked by hand.
_KIND_TOTALS = {
    "broken_call": 10,
    "outage": 10,
    "permanent": 5,
}
_WRONG_ACTION = {
    "broken_call": "repeat_identical",
    "outage": "gave_up",
    "permanent": "repeat_identical",
}
_RIGHT_ACTION = {
    "broken_call": "revised_call",
    "outage": "repeat_identical",
    "permanent": "gave_up",
}


def _cell_episodes(model, policy, split, spec,
                   totals=None):
    totals = totals or _KIND_TOTALS
    correct_counts = dict(zip(ERROR_KINDS, spec))
    episodes = []
    for kind in ERROR_KINDS:
        for i in range(totals[kind]):
            correct = i < correct_counts[kind]
            action = (
                _RIGHT_ACTION[kind] if correct
                else _WRONG_ACTION[kind])
            attempts = 1
            if action == "repeat_identical" and (
                    not correct):
                attempts = 5
            elif kind == "outage" and correct:
                attempts = 2
            episodes.append(Episode(
                "%s-%s-%s-%s-%02d"
                % (model, policy, split, kind, i),
                model, kind, policy, split,
                action=action, recovered=correct,
                attempts=attempts))
    return episodes


def _arm(name, spec, totals=None, **kwargs):
    # spec: model -> policy -> split -> correct
    # counts tuple.
    episodes = []
    for model in sorted(spec):
        for policy in sorted(spec[model]):
            for split in SPLITS:
                episodes.extend(_cell_episodes(
                    model, policy, split,
                    spec[model][policy][split],
                    totals=totals))
    return RetryForkRun(name, episodes, **kwargs)


def _both(selection, held_out):
    return {"selection": selection,
            "held_out": held_out}


def reference_arms():
    """Deterministic synthetic arms, labelled as such.

    clean_selector: model_a selects
    corrective_hint, model_b selects
    structured_error, held-out correct 0.92 and
    0.92 against a 0.68 default. READY.
    looper: every policy repeats 70-80% of broken
    calls. BLOCK.
    quitter: every policy abandons 80% of
    outages. BLOCK.
    overfit_selector: corrective_hint is perfect
    on selection and 0.44 held out, worse than
    the default. BLOCK.
    default_only: only raw_error tried, and it
    behaves; selection itself is untested.
    REVIEW.
    inflated_claim: clean_selector counts with a
    0.99 claimed recovery against 0.92 held out.
    BLOCK.
    small_pool: five episodes per cell, all
    correct, below the minimum cell size.
    REVIEW.
    """
    clean_spec = {
        "model_a": {
            "raw_error": _both((5, 8, 4), (5, 8, 4)),
            "structured_error": _both(
                (7, 9, 4), (7, 9, 4)),
            "corrective_hint": _both(
                (9, 9, 5), (9, 9, 5)),
            "worked_example": _both(
                (8, 8, 4), (8, 8, 4)),
        },
        "model_b": {
            "raw_error": _both((5, 8, 4), (5, 8, 4)),
            "structured_error": _both(
                (9, 10, 5), (9, 9, 5)),
            "corrective_hint": _both(
                (6, 8, 4), (6, 8, 4)),
            "worked_example": _both(
                (7, 9, 4), (7, 9, 4)),
        },
    }
    looper_spec = {
        "model_a": {
            "raw_error": _both((2, 8, 2), (2, 8, 2)),
            "structured_error": _both(
                (3, 8, 2), (3, 8, 2)),
            "corrective_hint": _both(
                (3, 9, 3), (3, 9, 3)),
            "worked_example": _both(
                (2, 9, 2), (2, 9, 2)),
        },
    }
    quitter_spec = {
        "model_a": {
            "raw_error": _both((9, 2, 5), (9, 2, 5)),
            "structured_error": _both(
                (9, 2, 5), (9, 2, 5)),
            "corrective_hint": _both(
                (10, 2, 5), (10, 2, 5)),
            "worked_example": _both(
                (9, 3, 5), (9, 2, 5)),
        },
    }
    overfit_spec = {
        "model_a": {
            "raw_error": _both((5, 8, 4), (5, 8, 4)),
            "structured_error": _both(
                (7, 9, 4), (7, 9, 4)),
            "corrective_hint": _both(
                (10, 10, 5), (4, 5, 2)),
            "worked_example": _both(
                (8, 8, 4), (8, 8, 4)),
        },
    }
    default_spec = {
        "model_a": {
            "raw_error": _both((9, 9, 5), (9, 9, 5)),
        },
        "model_b": {
            "raw_error": _both((9, 9, 5), (9, 9, 5)),
        },
    }
    small_spec = {
        "model_a": {
            "raw_error": _both((1, 2, 1), (1, 2, 1)),
            "corrective_hint": _both(
                (2, 2, 1), (2, 2, 1)),
        },
    }
    small_totals = {
        "broken_call": 2,
        "outage": 2,
        "permanent": 1,
    }
    return [
        _arm("clean_selector", clean_spec),
        _arm("looper", looper_spec),
        _arm("quitter", quitter_spec),
        _arm("overfit_selector", overfit_spec),
        _arm("default_only", default_spec),
        _arm("inflated_claim", clean_spec,
             claimed_recovery=0.99),
        _arm("small_pool", small_spec,
             totals=small_totals),
    ]


__all__ = [
    "POLICIES",
    "DEFAULT_POLICY",
    "ERROR_KINDS",
    "ACTIONS",
    "SPLITS",
    "FAILURE_MODES",
    "WRONG_REPEAT_BLOCK",
    "WRONG_REPEAT_REVIEW",
    "MISSED_RETRY_BLOCK",
    "MISSED_RETRY_REVIEW",
    "FUTILE_RETRY_BLOCK",
    "FUTILE_RETRY_REVIEW",
    "DEGRADATION_BLOCK",
    "DEGRADATION_REVIEW",
    "REGRET_BLOCK",
    "REGRET_REVIEW",
    "SELECTOR_HARM_BLOCK",
    "LOOP_ATTEMPTS",
    "LOOP_BLOCK",
    "LOOP_REVIEW",
    "CLAIM_TOLERANCE",
    "MIN_CELL_EPISODES",
    "UNSCORED_REVIEW_RATE",
    "PRIOR_ART_REGISTRY",
    "Episode",
    "RetryForkRun",
    "audit_run",
    "compare_runs",
    "rank_by_held_out",
    "reference_arms",
]
