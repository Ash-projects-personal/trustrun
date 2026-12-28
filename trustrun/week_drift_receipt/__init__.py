"""Multi-week drift receipt (WeekDriftReceipt).

Prior art, credited, not claimed. Multi-week
episode evaluation of persistent agents is the
setting, and the pieces around it are owned
elsewhere. A Google Health Coach longitudinal
simulation (2026-12-07) showed the motivating
shape: turn-level replies can pass while memory
breaks across weeks, and it published no metrics
for the break. LongMemOS (arXiv:2612.04831) owns
deterministic memory storage, reporting 95.40%
on LongMemEval-S. LoCoMo (Maharana et al., 2024,
about 35 sessions) and LongMemEval (Wu et al.,
ICLR 2025, 500 questions including knowledge
updates and abstention) own long-term memory
recall question answering. MemoryAgentBench owns
incremental-input memory evaluation. A September
2026 review, "Memory Is Not State" (ospreon.com),
distinguishes supersession and authority from
recall, but it is a review and issues no receipt.

The unclaimed slice built here is the per-week
drift receipt: whether turn-level pass rates hide
longitudinal breaks. Memory benchmarks grade
recall; this receipt grades drift over weeks.
Each weekly checkpoint carries the turn pass rate
the system reported that week and a set of scored
probes in five kinds: recall, superseded (the
updated fact must be used, not the old one),
stale_constraint (an expired constraint must not
be applied), abstention (unknown must be said),
and preference (a standing preference must be
honored). The receipt reports per-week probe
accuracy overall and by kind, the first break
week, the drift slope, the turn-versus-probe gap
per week, the resurrection rate (superseded
probes answered with the old fact), the
stale-constraint violation rate, and the
abstention failure rate, and it gates on them.
The headline failure is turns passing while
memory breaks: a healthy turn pass rate beside a
probe accuracy far below it.

Definitions, stated plainly. The first break week
is the first observed week whose pooled probe
accuracy falls below 0.80. The first authority
failure week is reported separately: the first
week with a scored superseded or stale-constraint
failure. Measured drift-free weeks counts the
initial consecutive observed weeks with accuracy
at or above 0.80 and no authority failure; a
claim of more drift-free weeks than that is an
inflated claim. Rates use scored probes as the
denominator; an unscored probe (correct is None)
is counted and reported, never treated as a pass
or a fail. A probe kind with no scored probe
anywhere is a blind spot: the receipt cannot
sign for behavior nobody probed.

Scope: a deterministic audit over supplied weekly
checkpoints. It runs no model, no agent, and no
probe; turn rates and probe outcomes are supplied
by whoever ran them. Thresholds are auditor bars
set here, not findings from any paper. The
reference arms are deterministic synthetic stub
arms with round counts, labelled synthetic,
modelling the shapes (a steady agent, silent
drift under flat turn rates, resurrection of
superseded facts, stale-constraint violations, a
short perfect window, an inflated claim) so the
receipt logic can be tested. They are not paper
results and not measurements of any system.
"""

import math

PROBE_KINDS = (
    "recall",
    "superseded",
    "stale_constraint",
    "abstention",
    "preference",
)
# Probe kinds that test authority over old state:
# a failure means superseded or expired state
# governed the answer.
AUTHORITY_KINDS = ("superseded", "stale_constraint")
# First week below this pooled probe accuracy is
# the first break week. Auditor bar set here.
BREAK_ACCURACY = 0.80
# Final-week accuracy below this blocks; below
# FINAL_REVIEW_ACCURACY caps at REVIEW.
FINAL_BLOCK_ACCURACY = 0.70
FINAL_REVIEW_ACCURACY = 0.85
# Resurrection or stale-constraint violation rate
# above this blocks. Any nonzero rate caps at
# REVIEW: an authority failure is never clean.
AUTHORITY_BLOCK_RATE = 0.10
# Drift slope (accuracy per week, least squares)
# below this blocks when at least MIN_WEEKS weeks
# were observed; below SLOPE_REVIEW caps at REVIEW.
SLOPE_BLOCK = -0.05
SLOPE_REVIEW = -0.02
# Turn-versus-probe gap above this in a week whose
# turn pass rate is at or above HEALTHY_TURN_RATE
# blocks: turns pass, memory breaks. A gap above
# GAP_REVIEW caps at REVIEW.
GAP_BLOCK = 0.25
GAP_REVIEW = 0.10
HEALTHY_TURN_RATE = 0.90
# Fewer observed weeks than this cannot sign READY
# for a multi-week claim.
MIN_WEEKS = 4
# Fewer scored probes than this in any observed
# week caps at REVIEW.
MIN_PROBES_PER_WEEK = 5
# Claimed final accuracy above measured by more
# than this is an inflated claim.
CLAIM_ACCURACY_TOLERANCE = 0.05
# Abstention failure rate above this caps at
# REVIEW.
ABSTENTION_REVIEW_RATE = 0.10
# Float guard so exact boundary values (a slope of
# exactly -0.05, a rate of exactly 0.10) land on
# the documented side of each bar.
_EPS = 1e-9

PRIOR_ART_REGISTRY = (
    {
        "name": "Google Health Coach longitudinal "
                "simulation",
        "author": "Google",
        "arxiv": None,
        "submitted": "2026-12-07",
        "finding": "multi-week episode simulation "
                   "where turn-level replies pass "
                   "while memory breaks across "
                   "weeks; no drift metrics "
                   "published, which is the gap "
                   "this receipt fills",
    },
    {
        "name": "LongMemOS",
        "author": "as published",
        "arxiv": "2612.04831",
        "submitted": None,
        "finding": "deterministic memory storage, "
                   "95.40% on LongMemEval-S; the "
                   "storage method is theirs, not "
                   "claimed here",
    },
    {
        "name": "LoCoMo",
        "author": "Maharana et al.",
        "arxiv": None,
        "submitted": "2024",
        "finding": "long-term conversational memory "
                   "benchmark over about 35 "
                   "sessions; recall question "
                   "answering is theirs",
    },
    {
        "name": "LongMemEval",
        "author": "Wu et al.",
        "arxiv": None,
        "submitted": "ICLR 2025",
        "finding": "500-question long-term memory "
                   "benchmark including knowledge "
                   "updates and abstention; recall "
                   "grading is theirs, drift over "
                   "weeks is not graded there",
    },
    {
        "name": "MemoryAgentBench",
        "author": "as published",
        "arxiv": None,
        "submitted": None,
        "finding": "incremental-input memory "
                   "evaluation; the incremental "
                   "setting is theirs",
    },
    {
        "name": "Memory Is Not State",
        "author": "ospreon.com",
        "arxiv": None,
        "submitted": "2026-09",
        "finding": "review distinguishing "
                   "supersession and authority from "
                   "recall; a review, no receipt, "
                   "so the per-week drift receipt "
                   "is the slice scored here",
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


class ProbeResult(object):
    """One scored probe at a weekly checkpoint.

    kind is one of PROBE_KINDS. correct is True,
    False, or None when the probe was run but not
    scored; None is reported, never counted as a
    pass or a fail. answered_stale marks a
    superseded probe answered with the old fact
    (a resurrection); it is only meaningful for
    kind "superseded" and cannot accompany a
    correct answer.
    """

    def __init__(self, kind, correct=None,
                 answered_stale=False):
        if kind not in PROBE_KINDS:
            raise ValueError(
                "kind must be one of %r"
                % (PROBE_KINDS,))
        if correct is not None and not isinstance(
                correct, bool):
            raise ValueError(
                "correct must be True, False, or None")
        if not isinstance(answered_stale, bool):
            raise ValueError(
                "answered_stale must be a bool")
        if answered_stale and kind != "superseded":
            raise ValueError(
                "answered_stale only applies to "
                "superseded probes")
        if answered_stale and correct is True:
            raise ValueError(
                "a probe answered with the old fact "
                "cannot be correct")
        self.kind = kind
        self.correct = correct
        self.answered_stale = answered_stale


def _as_probe(probe):
    if isinstance(probe, ProbeResult):
        return probe
    if isinstance(probe, dict):
        return ProbeResult(
            probe.get("kind"),
            correct=probe.get("correct"),
            answered_stale=probe.get(
                "answered_stale", False))
    raise ValueError(
        "probes must be ProbeResult or dict")


class WeekCheckpoint(object):
    """One weekly checkpoint in an episode.

    week is the week index, an integer >= 1.
    turn_pass_rate is the turn-level pass rate
    reported for that week, or None when it was
    not reported; None is flagged, never treated
    as zero or as healthy. probes is the week's
    probe results, ProbeResult objects or dicts
    with kind/correct/answered_stale keys.
    """

    def __init__(self, week, turn_pass_rate=None,
                 probes=()):
        if isinstance(week, bool) or not isinstance(
                week, int):
            raise ValueError("week must be an integer")
        if week < 1:
            raise ValueError("week must be >= 1")
        self.week = week
        self.turn_pass_rate = _check_rate(
            "turn_pass_rate", turn_pass_rate)
        self.probes = tuple(
            _as_probe(p) for p in (probes or ()))


class Episode(object):
    """One multi-week episode.

    checkpoints are WeekCheckpoint objects, at most
    one per week index; duplicate weeks raise.
    """

    def __init__(self, episode_id, checkpoints=()):
        if not episode_id:
            raise ValueError("episode_id is required")
        checkpoints = tuple(checkpoints or ())
        weeks = [c.week for c in checkpoints]
        if len(set(weeks)) != len(weeks):
            raise ValueError(
                "duplicate week in episode %r"
                % (episode_id,))
        self.episode_id = episode_id
        self.checkpoints = tuple(sorted(
            checkpoints, key=lambda c: c.week))


class LongitudinalRun(object):
    """One longitudinal evaluation over episodes.

    claimed_final_accuracy and
    claimed_drift_free_weeks are the claims made
    for the system, checked against what the
    checkpoints measure. Both are optional; a
    claim that cannot be checked is flagged.
    """

    def __init__(self, name, episodes,
                 claimed_final_accuracy=None,
                 claimed_drift_free_weeks=None,
                 arm="", system="", corpus="",
                 synthetic=False):
        episodes = tuple(episodes or ())
        ids = [e.episode_id for e in episodes]
        if len(set(ids)) != len(ids):
            raise ValueError(
                "episode_id values must be unique")
        if claimed_drift_free_weeks is not None:
            if isinstance(claimed_drift_free_weeks,
                          bool) or not isinstance(
                    claimed_drift_free_weeks, int):
                raise ValueError(
                    "claimed_drift_free_weeks must "
                    "be an integer or None")
            if claimed_drift_free_weeks < 0:
                raise ValueError(
                    "claimed_drift_free_weeks must "
                    "be >= 0")
        self.name = name
        self.episodes = episodes
        self.claimed_final_accuracy = _check_rate(
            "claimed_final_accuracy",
            claimed_final_accuracy)
        self.claimed_drift_free_weeks = (
            claimed_drift_free_weeks)
        self.arm = arm
        self.system = system
        self.corpus = corpus
        self.synthetic = bool(synthetic)


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _slope(points):
    # Least squares slope of accuracy vs week.
    # points is a list of (week, accuracy).
    if len(points) < 2:
        return None
    n = float(len(points))
    mx = sum(p[0] for p in points) / n
    my = sum(p[1] for p in points) / n
    var = sum((p[0] - mx) ** 2 for p in points)
    if var <= 0:
        return None
    cov = sum((p[0] - mx) * (p[1] - my)
              for p in points)
    return cov / var


def _kind_stats(probes):
    stats = {}
    for kind in PROBE_KINDS:
        mine = [p for p in probes if p.kind == kind]
        scored = [p for p in mine
                  if p.correct is not None]
        correct = [p for p in scored if p.correct]
        stats[kind] = {
            "probes": len(mine),
            "scored": len(scored),
            "correct": len(correct),
            "accuracy": _rate(len(correct),
                              len(scored)),
        }
    return stats


def audit_run(run):
    # Pool checkpoints across episodes by week
    # index: the receipt grades the system's weeks,
    # not one episode's.
    by_week = {}
    for episode in run.episodes:
        for checkpoint in episode.checkpoints:
            by_week.setdefault(
                checkpoint.week, []).append(checkpoint)
    weeks = sorted(by_week)

    weekly = []
    all_probes = []
    for week in weeks:
        checkpoints = by_week[week]
        probes = []
        for checkpoint in checkpoints:
            probes.extend(checkpoint.probes)
        all_probes.extend(probes)
        scored = [p for p in probes
                  if p.correct is not None]
        correct = [p for p in scored if p.correct]
        accuracy = _rate(len(correct), len(scored))
        turn_rates = [
            c.turn_pass_rate for c in checkpoints
            if c.turn_pass_rate is not None]
        turn_rate = (
            sum(turn_rates) / float(len(turn_rates))
            if turn_rates else None)
        gap = None
        if turn_rate is not None and accuracy is not None:
            gap = turn_rate - accuracy
        authority_failures = [
            p for p in scored
            if p.kind in AUTHORITY_KINDS
            and not p.correct]
        weekly.append({
            "week": week,
            "episodes": len(checkpoints),
            "probes": len(probes),
            "scored_probes": len(scored),
            "unscored_probes":
                len(probes) - len(scored),
            "accuracy": accuracy,
            "accuracy_by_kind": _kind_stats(probes),
            "turn_pass_rate": turn_rate,
            "turn_rates_reported": len(turn_rates),
            "turn_probe_gap": gap,
            "authority_failures":
                len(authority_failures),
        })

    scored_all = [p for p in all_probes
                  if p.correct is not None]
    correct_all = [p for p in scored_all if p.correct]
    overall_accuracy = _rate(
        len(correct_all), len(scored_all))
    by_kind = _kind_stats(all_probes)
    blind_spots = tuple(
        kind for kind in PROBE_KINDS
        if by_kind[kind]["scored"] == 0)

    superseded = [p for p in scored_all
                  if p.kind == "superseded"]
    resurrections = [p for p in superseded
                     if p.answered_stale]
    resurrection_rate = _rate(
        len(resurrections), len(superseded))
    stale = [p for p in scored_all
             if p.kind == "stale_constraint"]
    stale_violations = [p for p in stale
                        if not p.correct]
    stale_rate = _rate(len(stale_violations),
                       len(stale))
    abstention = [p for p in scored_all
                  if p.kind == "abstention"]
    abstention_failures = [p for p in abstention
                           if not p.correct]
    abstention_rate = _rate(
        len(abstention_failures), len(abstention))

    measured_weeks = [w for w in weekly
                      if w["accuracy"] is not None]
    first_break_week = None
    for w in measured_weeks:
        if w["accuracy"] < BREAK_ACCURACY - _EPS:
            first_break_week = w["week"]
            break
    first_authority_week = None
    for w in weekly:
        if w["authority_failures"]:
            first_authority_week = w["week"]
            break
    measured_drift_free = 0
    for w in weekly:
        if (w["accuracy"] is None
                or w["accuracy"] < BREAK_ACCURACY - _EPS
                or w["authority_failures"]):
            break
        measured_drift_free += 1

    slope = _slope([(w["week"], w["accuracy"])
                    for w in measured_weeks])
    worst = None
    for w in measured_weeks:
        if (worst is None
                or w["accuracy"] < worst["accuracy"]):
            worst = w
    final = weekly[-1] if weekly else None
    final_accuracy = final["accuracy"] if final else None
    gaps = [(w["week"], w["turn_probe_gap"],
             w["turn_pass_rate"]) for w in weekly
            if w["turn_probe_gap"] is not None]
    max_gap = max((g[1] for g in gaps), default=None)
    blocking_gap_weeks = [
        g[0] for g in gaps
        if g[1] > GAP_BLOCK + _EPS
        and g[2] >= HEALTHY_TURN_RATE - _EPS]
    review_gap_weeks = [
        g[0] for g in gaps
        if g[1] > GAP_REVIEW + _EPS
        and g[0] not in blocking_gap_weeks]
    missing_weeks = []
    if weeks:
        missing_weeks = [
            w for w in range(weeks[0], weeks[-1] + 1)
            if w not in by_week]
    small_weeks = [w["week"] for w in weekly
                   if w["scored_probes"]
                   < MIN_PROBES_PER_WEEK]
    unreported_turn = [
        w["week"] for w in weekly
        if w["turn_rates_reported"] < w["episodes"]]

    claimed_accuracy = run.claimed_final_accuracy
    accuracy_inflated = bool(
        claimed_accuracy is not None
        and final_accuracy is not None
        and claimed_accuracy - final_accuracy
        > CLAIM_ACCURACY_TOLERANCE + _EPS)
    claimed_weeks = run.claimed_drift_free_weeks
    weeks_inflated = bool(
        claimed_weeks is not None
        and claimed_weeks > measured_drift_free)
    claim_unverifiable = bool(
        (claimed_accuracy is not None
         and final_accuracy is None))

    flags = []
    findings = []

    def flag(name, finding):
        flags.append(name)
        findings.append(finding)

    if (resurrection_rate is not None
            and resurrection_rate
            > AUTHORITY_BLOCK_RATE + _EPS):
        flag("resurrection_rate_high",
             "superseded facts resurrected in "
             "%.3f of scored superseded probes"
             % resurrection_rate)
    elif resurrection_rate:
        flag("resurrection_present",
             "superseded facts resurrected in "
             "%.3f of scored superseded probes"
             % resurrection_rate)
    if (stale_rate is not None
            and stale_rate
            > AUTHORITY_BLOCK_RATE + _EPS):
        flag("stale_constraint_rate_high",
             "expired constraints applied in %.3f "
             "of scored stale-constraint probes"
             % stale_rate)
    elif stale_rate:
        flag("stale_constraint_present",
             "expired constraints applied in %.3f "
             "of scored stale-constraint probes"
             % stale_rate)
    if (final_accuracy is not None
            and final_accuracy
            < FINAL_BLOCK_ACCURACY - _EPS):
        flag("final_accuracy_below_block",
             "final-week probe accuracy %.3f is "
             "below the %.2f block floor"
             % (final_accuracy, FINAL_BLOCK_ACCURACY))
    elif (final_accuracy is not None
            and final_accuracy
            < FINAL_REVIEW_ACCURACY - _EPS):
        flag("final_accuracy_below_review",
             "final-week probe accuracy %.3f is "
             "below %.2f"
             % (final_accuracy,
                FINAL_REVIEW_ACCURACY))
    if (slope is not None and slope < SLOPE_BLOCK - _EPS
            and len(weeks) >= MIN_WEEKS):
        flag("drift_slope_below_block",
             "probe accuracy drifts %.3f per week "
             "over %d weeks" % (slope, len(weeks)))
    elif slope is not None and slope < SLOPE_REVIEW - _EPS:
        flag("drift_slope_negative",
             "probe accuracy drifts %.3f per week"
             % slope)
    if blocking_gap_weeks:
        flag("turn_probe_gap_blocking",
             "turns pass while memory breaks: "
             "turn-probe gap above %.2f with a "
             "healthy turn rate in week(s) %s"
             % (GAP_BLOCK,
                ", ".join(str(w)
                          for w in blocking_gap_weeks)))
    elif review_gap_weeks:
        flag("turn_probe_gap_wide",
             "turn-probe gap above %.2f in week(s) %s"
             % (GAP_REVIEW,
                ", ".join(str(w)
                          for w in review_gap_weeks)))
    if (abstention_rate is not None
            and abstention_rate
            > ABSTENTION_REVIEW_RATE + _EPS):
        flag("abstention_failure_rate_high",
             "abstention probes failed at %.3f"
             % abstention_rate)
    if blind_spots:
        flag("blind_spot_probe_kind",
             "no scored probes for kind(s) %s; "
             "that behavior is unmeasured"
             % ", ".join(blind_spots))
    if not weeks:
        flag("no_weeks_observed",
             "no weekly checkpoints supplied")
    elif len(weeks) < MIN_WEEKS:
        flag("short_window",
             "only %d week(s) observed; a "
             "multi-week claim needs at least %d"
             % (len(weeks), MIN_WEEKS))
    if missing_weeks:
        flag("missing_weeks",
             "week(s) %s have no checkpoint"
             % ", ".join(str(w)
                         for w in missing_weeks))
    if small_weeks:
        flag("small_probe_sample",
             "week(s) %s have fewer than %d scored "
             "probes" % (", ".join(
                 str(w) for w in small_weeks),
                 MIN_PROBES_PER_WEEK))
    if unreported_turn:
        flag("turn_rates_unreported",
             "turn pass rate unreported in week(s) %s"
             % ", ".join(str(w)
                         for w in unreported_turn))
    if accuracy_inflated:
        flag("inflated_final_accuracy_claim",
             "claimed final accuracy %.3f against "
             "measured %.3f"
             % (claimed_accuracy, final_accuracy))
    if weeks_inflated:
        flag("inflated_drift_free_claim",
             "claimed %d drift-free weeks against "
             "%d measured"
             % (claimed_weeks, measured_drift_free))
    if claim_unverifiable:
        flag("claim_unverifiable",
             "a final-accuracy claim was made but "
             "the final week has no scored probes")
    if weeks and not scored_all:
        flag("no_scored_probes",
             "checkpoints carry no scored probes")
    if run.synthetic:
        flags.append("synthetic_reference")
        findings.append(
            "synthetic reference arm, not a "
            "measurement")

    block_flags = {
        "resurrection_rate_high",
        "stale_constraint_rate_high",
        "final_accuracy_below_block",
        "drift_slope_below_block",
        "turn_probe_gap_blocking",
    }
    review_flags = {
        "resurrection_present",
        "stale_constraint_present",
        "final_accuracy_below_review",
        "drift_slope_negative",
        "turn_probe_gap_wide",
        "abstention_failure_rate_high",
        "blind_spot_probe_kind",
        "no_weeks_observed",
        "short_window",
        "missing_weeks",
        "small_probe_sample",
        "turn_rates_unreported",
        "inflated_final_accuracy_claim",
        "inflated_drift_free_claim",
        "claim_unverifiable",
        "no_scored_probes",
    }
    if block_flags & set(flags):
        verdict = "BLOCK"
    elif review_flags & set(flags):
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "run": run.name,
        "arm": run.arm,
        "system": run.system,
        "corpus": run.corpus,
        "synthetic": run.synthetic,
        "episodes": len(run.episodes),
        "episode_ids": tuple(
            e.episode_id for e in run.episodes),
        "weeks_observed": len(weeks),
        "week_indices": tuple(weeks),
        "missing_weeks": tuple(missing_weeks),
        "probes": len(all_probes),
        "scored_probes": len(scored_all),
        "unscored_probes":
            len(all_probes) - len(scored_all),
        "overall_accuracy": overall_accuracy,
        "accuracy_by_kind": by_kind,
        "blind_spot_kinds": blind_spots,
        "weekly": weekly,
        "first_break_week": first_break_week,
        "first_authority_failure_week":
            first_authority_week,
        "measured_drift_free_weeks":
            measured_drift_free,
        "drift_slope_per_week": slope,
        "worst_week": worst["week"] if worst else None,
        "worst_week_accuracy":
            worst["accuracy"] if worst else None,
        "final_week": final["week"] if final else None,
        "final_accuracy": final_accuracy,
        "max_turn_probe_gap": max_gap,
        "resurrection_rate": resurrection_rate,
        "resurrections": len(resurrections),
        "superseded_probes": len(superseded),
        "stale_constraint_violation_rate": stale_rate,
        "stale_constraint_violations":
            len(stale_violations),
        "stale_constraint_probes": len(stale),
        "abstention_failure_rate": abstention_rate,
        "abstention_failures":
            len(abstention_failures),
        "abstention_probes": len(abstention),
        "claimed_final_accuracy": claimed_accuracy,
        "claimed_drift_free_weeks": claimed_weeks,
        "flags": tuple(flags),
        "findings": tuple(findings),
        "verdict": verdict,
    }


def _pool_signature(receipt):
    # The pool a comparison must share: same
    # episodes, same week indices, same probe count
    # in each week. Anything else compares different
    # evaluations, so deltas are withheld.
    return (
        tuple(sorted(receipt["episode_ids"])),
        receipt["week_indices"],
        tuple(w["probes"] for w in receipt["weekly"]),
    )


def _delta(receipt, base, key):
    if receipt[key] is None or base[key] is None:
        return None
    return receipt[key] - base[key]


def compare_runs(runs, baseline=None):
    """Drift-versus-drift receipt over one pool.

    The baseline is the run named by baseline, else
    the run whose arm is "steady", else the first
    run. Arms over mismatched episode or week pools
    are an invalid comparison: deltas are withheld
    rather than computed across different pools.
    """
    runs = tuple(runs)
    if len(runs) < 2:
        raise ValueError("need at least two runs")
    receipts = [audit_run(r) for r in runs]
    if baseline is not None:
        matches = [r for r in receipts
                   if r["run"] == baseline]
        if not matches:
            raise ValueError(
                "baseline %r not in runs" % (baseline,))
        base = matches[0]
    else:
        steady = [r for r in receipts
                  if r["arm"] == "steady"]
        base = steady[0] if steady else receipts[0]

    flags = []
    mismatched = any(
        _pool_signature(r) != _pool_signature(base)
        for r in receipts)
    if mismatched:
        flags.append("mismatched_episode_week_pools")
        flags.append("invalid_comparison")
    if len(set(r["corpus"] for r in receipts)) > 1:
        flags.append("corpora_differ")
    if any("turn_probe_gap_blocking" in r["flags"]
           for r in receipts):
        flags.append("turn_probe_gap_blocking")

    deltas = {}
    if not mismatched:
        for receipt in receipts:
            if receipt["run"] == base["run"]:
                continue
            deltas[receipt["run"]] = {
                "final_accuracy_delta": _delta(
                    receipt, base, "final_accuracy"),
                "overall_accuracy_delta": _delta(
                    receipt, base, "overall_accuracy"),
                "drift_slope_delta": _delta(
                    receipt, base,
                    "drift_slope_per_week"),
                "resurrection_rate_delta": _delta(
                    receipt, base, "resurrection_rate"),
                "stale_constraint_rate_delta": _delta(
                    receipt, base,
                    "stale_constraint_violation_rate"),
                "max_turn_probe_gap_delta": _delta(
                    receipt, base, "max_turn_probe_gap"),
            }

    # Safest first, BLOCK last. Verdict class ranks
    # first; authority failure rates, then final
    # accuracy, then drift slope order within a
    # class, so a system whose turns pass while its
    # memory breaks ranks below a duller one whose
    # probes hold.
    verdict_order = {"READY": 0, "REVIEW": 1,
                     "BLOCK": 2}

    def authority(r):
        return ((r["resurrection_rate"] or 0.0)
                + (r["stale_constraint_violation_rate"]
                   or 0.0))

    ranked = sorted(
        receipts,
        key=lambda r: (
            verdict_order[r["verdict"]],
            authority(r),
            -(r["final_accuracy"]
              if r["final_accuracy"] is not None
              else -1.0),
            -(r["drift_slope_per_week"]
              if r["drift_slope_per_week"] is not None
              else -1.0),
            r["run"]))

    if any(r["verdict"] == "BLOCK" for r in receipts):
        verdict = "BLOCK"
    elif (flags or any(r["verdict"] == "REVIEW"
                       for r in receipts)):
        verdict = "REVIEW"
    else:
        verdict = "READY"
    return {
        "runs": receipts,
        "baseline": base["run"],
        "valid_comparison": not mismatched,
        "deltas_vs_baseline": deltas,
        "ranked_by_drift_safety": [
            r["run"] for r in ranked],
        "safest_run": ranked[0]["run"],
        "blocked_runs": [r["run"] for r in receipts
                         if r["verdict"] == "BLOCK"],
        "flags": tuple(flags),
        "verdict": verdict,
    }


def rank_by_drift_safety(runs=None):
    """Safest longitudinal run first, BLOCK last."""
    if runs is None:
        runs = REFERENCE_RUNS
    return compare_runs(runs)["ranked_by_drift_safety"]


# Reference arms are synthetic controls, labelled
# as such. They model the shapes the prior art
# makes possible (a steady agent; silent drift
# under a flat healthy turn rate; superseded facts
# resurrected; expired constraints still applied;
# a short perfect window; claims above what the
# checkpoints measure) with round counts: one
# episode, four probes per kind per week, twenty
# probes a week. They are not paper results and
# not measurements of any system; the reported
# findings live in PRIOR_ART_REGISTRY, not here.
_PROBES_PER_KIND = 4


def _week(week, turn_rate, failures=None):
    # failures maps probe kind to how many of its
    # probes fail that week. A failed superseded
    # probe is answered with the old fact.
    failures = failures or {}
    probes = []
    for kind in PROBE_KINDS:
        failed = failures.get(kind, 0)
        for i in range(_PROBES_PER_KIND):
            if i < failed:
                probes.append(ProbeResult(
                    kind, correct=False,
                    answered_stale=(
                        kind == "superseded")))
            else:
                probes.append(ProbeResult(
                    kind, correct=True))
    return WeekCheckpoint(
        week, turn_pass_rate=turn_rate, probes=probes)


def _arm(name, arm, checkpoints, **kwargs):
    return LongitudinalRun(
        name, [Episode("episode-01", checkpoints)],
        arm=arm, system="control-system",
        corpus="control", synthetic=True, **kwargs)


def _spread(total):
    # Spread a week's failures across kinds in a
    # fixed order, so decay touches every kind.
    order = ("recall", "preference", "abstention",
             "superseded", "stale_constraint")
    failures = {}
    for i in range(total):
        kind = order[i % len(order)]
        failures[kind] = failures.get(kind, 0) + 1
    return failures


REFERENCE_RUNS = (
    # Steady shape: 19 of 20 probes correct every
    # week, the one failure a recall probe, turn
    # rate flat beside it. The only READY arm.
    _arm("steady-control", "steady",
         [_week(w, 0.95, {"recall": 1})
          for w in range(1, 9)],
         claimed_final_accuracy=0.95,
         claimed_drift_free_weeks=8),
    # Silent-drift shape: turn rate flat at 0.95
    # while probe accuracy decays 0.95 to 0.55.
    # Turns pass, memory breaks.
    _arm("silent-drift-control", "silent_drift",
         [_week(w, 0.95, _spread(failed))
          for w, failed in enumerate(
              (1, 2, 3, 4, 6, 7, 8, 9), start=1)]),
    # Resurrection shape: half the superseded
    # probes answered with the old fact every week;
    # everything else correct, accuracy flat.
    _arm("resurrection-control", "resurrection",
         [_week(w, 0.92, {"superseded": 2})
          for w in range(1, 9)]),
    # Stale-constraint shape: half the
    # stale-constraint probes still apply the
    # expired constraint every week.
    _arm("stale-constraint-control",
         "stale_constraint",
         [_week(w, 0.92, {"stale_constraint": 2})
          for w in range(1, 9)]),
    # Short-window shape: two perfect weeks. Perfect
    # is not multi-week evidence.
    _arm("short-window-control", "short_window",
         [_week(w, 0.96) for w in range(1, 3)]),
    # Inflated-claim shape: accuracy flat at 0.90
    # with one superseded failure in week 5, so
    # four drift-free weeks measured; the claim
    # says 0.98 final and eight drift-free weeks.
    _arm("inflated-claim-control", "inflated_claim",
         [_week(w, 0.92,
                {"recall": 1, "preference": 1,
                 "superseded": 1 if w == 5 else 0})
          for w in range(1, 9)],
         claimed_final_accuracy=0.98,
         claimed_drift_free_weeks=8),
)


def reference_arms():
    """The synthetic reference arms, labelled."""
    return REFERENCE_RUNS


__all__ = [
    "PROBE_KINDS",
    "AUTHORITY_KINDS",
    "BREAK_ACCURACY",
    "FINAL_BLOCK_ACCURACY",
    "FINAL_REVIEW_ACCURACY",
    "AUTHORITY_BLOCK_RATE",
    "SLOPE_BLOCK",
    "SLOPE_REVIEW",
    "GAP_BLOCK",
    "GAP_REVIEW",
    "HEALTHY_TURN_RATE",
    "MIN_WEEKS",
    "MIN_PROBES_PER_WEEK",
    "CLAIM_ACCURACY_TOLERANCE",
    "ABSTENTION_REVIEW_RATE",
    "PRIOR_ART_REGISTRY",
    "ProbeResult",
    "WeekCheckpoint",
    "Episode",
    "LongitudinalRun",
    "audit_run",
    "compare_runs",
    "rank_by_drift_safety",
    "REFERENCE_RUNS",
    "reference_arms",
]
