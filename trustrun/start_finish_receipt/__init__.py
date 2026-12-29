"""Start finish receipt.

Prior art, credited, not claimed. Lyttelton,
Massenkoff, and Wilmers (The Anthropic
Institute Working Paper No. 2026-03, December
2026, Coding agents in the social sciences)
ran the study this receipt is anchored on:
among quantitative social scientists who had
not yet adopted coding agents, 400 were
randomly assigned Claude Code accounts and
560 served as control; six months later the
treated group started more empirical research
projects (about 14 percent more, as reported
in the paper and its coverage) but had not
finished more papers (submitted or posted
papers up 3.5 percent, 95 percent confidence
interval -6.4 to +14.5 percent, not
significant), and LLM-graded paper quality
and effort were indistinguishable from
control. The randomized design, the
start-versus-finish finding, and every number
in that paper are theirs, not claimed. The
abstract was verified on anthropic.com on
2026-12-29; the interval figures are as
reported in coverage of the paper the same
day. Generic agent completion accounting
also already exists as guidance and product
dashboards: completion rate over runs
started, abandonment, cost per completed
task, and time to done are published metrics
(for example mentoor.io outcome-metrics
guidance and Digital Applied's agentic
workflow completion panel, both accessed
2026-12-29). Those metrics, and any
dashboard that reports them, are not claimed
or relied on here. Adjacent receipts in this
project (DoneDrift, CommitLedger) audit
drift and commit ledgers, not completion
accounting against a control arm.

The unclaimed slice built here is an auditor
receipt over supplied project or task records
split into arms (treated against control, or
agent against baseline), separating starts
from finishes on separate denominators,
never blended into one productivity rate.
Start rate is starts over records in the
pool. Finish rate is finishes over records.
Completion rate is finishes over labeled
starts: conditional on starting, did it
finish. Abandonment rate is abandoned over
labeled starts. The gap between the first
two is the whole point: an arm can raise
starts while finishes stay flat, and a
dashboard that counts activity will call
that productivity. Start lift and finish
lift are relative changes against the
baseline arm, reported with the counts
behind them, and their difference is the
divergence. When effect estimates with
confidence intervals are supplied, as in a
randomized trial, the receipt reads
significance off the intervals: a finish
lift whose interval includes zero beside a
start lift whose interval excludes zero (or
a large measured start lift) is the named
finding, starts without finishes. Started
work that neither finished nor was abandoned
is work in progress; work in progress whose
last activity is stale past a threshold is a
zombie start, counted separately because it
inflates start counts while producing
nothing and quietly never dying. Time to
finish is summarized where timestamps are
supplied, and reopen or rework rate is
counted over labeled finishes, because a
finish that reopens was not finished. When
two arms ran the same project set, the
receipt checks whether their ranking flips
between start rate and finish rate; a
ranking that depends on which end of the
pipeline you read is not a ranking. Claimed
headline rates are checked against the
measured quantities, and conflation is
detected by name: a headline labelled
productivity or completion that matches the
start rate but not the finish rate blocks,
naming the quantity it actually matches.
Starting is not finishing, and this receipt
checks the label as well as the value.

Definitions, stated plainly. Each record is
one project or task opportunity in one arm:
whether it was started, whether it finished
(None when the finish label is missing,
which excludes the record from completion
and abandonment rates and is counted, never
scored as a finish or a failure), whether
it was abandoned (None when unlabeled),
start, finish, and last-activity times in
days on a shared clock (None when not
supplied), and whether a finished project
later reopened (None when unlabeled). A
finish, abandonment, or reopen without a
start, a project both finished and
abandoned, a reopen of an unfinished
project, and a finish time before the start
time are rejected as incoherent records,
not silently repaired. Undefined rates are
None, never zero: no labeled starts means
the completion rate does not exist, and
reporting it as zero would sign a completion
claim nobody measured, while reporting it
as one would sign the opposite.

Scope: a deterministic audit over supplied
records. It runs no model, no agent, and no
trial; labels, timestamps, effect estimates,
and claims are supplied by whoever ran the
work. Thresholds are auditor bars set here,
not findings from the credited studies. The
reference arms are deterministic synthetic
stub arms with round counts, labelled
synthetic, modelling the shapes (a clean
treated arm whose finishes keep pace with
its starts, the trial shape of starts up
and finishes flat with intervals supplied,
abandonment-heavy work, zombie work in
progress, two arms whose ranking flips
between starts and finishes, an inflated
productivity headline, a small pool, a pool
with missing finish labels) so the receipt
logic can be tested. They are not
measurements of any model, team, or trial.
"""

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited studies. The divergence
# bar is the centre of the receipt: starts
# rising a tenth or more while finishes lag
# by more than a tenth of relative lift is
# the trial shape, and no activity headline
# papers over it.
MIN_RECORDS = 20
MIN_LABELED_STARTS = 20
# Completion conditional on start. Below seven
# tenths most started work does not finish;
# below half, starting is mostly a way to
# generate unfinished work.
MIN_COMPLETION_REVIEW = 0.70
MIN_COMPLETION_BLOCK = 0.50
# Abandonment among labeled starts. A fifth
# abandoned is a review; two fifths means the
# pool is being started to be dropped.
MAX_ABANDONMENT_REVIEW = 0.20
MAX_ABANDONMENT_BLOCK = 0.40
# Zombie starts among started work: started,
# unfinished, unabandoned, and stale. A tenth
# is a review; a quarter means the start
# count is carrying dead work.
MAX_ZOMBIE_REVIEW = 0.10
MAX_ZOMBIE_BLOCK = 0.25
# Work in progress among started work. Some
# WIP is normal mid-window; past half, the
# window closed on mostly unfinished work.
MAX_WIP_REVIEW = 0.50
# Reopen or rework among labeled finishes. A
# finish that reopens was counted too early.
MAX_REOPEN_REVIEW = 0.10
MAX_REOPEN_BLOCK = 0.25
# Start lift that counts as large, and the
# divergence between start lift and finish
# lift that reviews or blocks. Divergence is
# only judged when the start lift itself is
# at least the large bar, so two flat arms do
# not trip it on noise.
MIN_LARGE_START_LIFT = 0.10
MAX_DIVERGENCE_REVIEW = 0.05
MAX_DIVERGENCE_BLOCK = 0.10
# Missing finish labels among starts: the
# receipt can only sign completion it can
# see. A tenth unlabeled is a review; none
# labeled at all leaves completion undefined,
# which is also a review, never a silent
# rate.
MAX_FINISH_UNLABELED_REVIEW = 0.10
# A ranking flip needs both differences past
# this margin, so a one-project wobble on
# either quantity is not reported as a flip.
FLIP_MARGIN = 0.02
# A claimed rate may differ from the measured
# rate by rounding, not by substance. The
# same tolerance decides whether a claim
# matches a quantity it was not labelled as.
MAX_CLAIM_GAP = 0.02
# Default staleness threshold for zombie
# starts, in days since last activity (or
# since start when no activity time is
# supplied).
DEFAULT_STALE_DAYS = 30.0

# Claim keys an operator may assert. headline
# is a single advertised number;
# headline_label says what it is advertised
# as, which is what makes conflation
# checkable. start_lift and finish_lift are
# relative lifts against the baseline arm.
CLAIM_KEYS = (
    "start_rate",
    "finish_rate",
    "completion_rate",
    "abandonment_rate",
    "start_lift",
    "finish_lift",
    "headline",
    "headline_label",
)
# Headline labels, normalised, mapped to the
# quantity each label promises. Productivity,
# output, and completion promise finishes:
# work that landed, not work that was begun.
# Activity and starts promise the start rate
# honestly and are checked against it.
HEADLINE_LABELS = {
    "productivity": "finish_rate",
    "productivity_gain": "finish_rate",
    "output": "finish_rate",
    "output_rate": "finish_rate",
    "finished": "finish_rate",
    "finish_rate": "finish_rate",
    "finishes": "finish_rate",
    "completion": "completion_rate",
    "completion_rate": "completion_rate",
    "completed": "completion_rate",
    "start_rate": "start_rate",
    "starts": "start_rate",
    "started": "start_rate",
    "activity": "start_rate",
    "activity_rate": "start_rate",
    "abandonment_rate": "abandonment_rate",
    "abandonment": "abandonment_rate",
}
# Quantities a mislabelled headline can match.
_RATE_QUANTITIES = (
    "start_rate",
    "finish_rate",
    "completion_rate",
)
# Effect-estimate keys an operator may supply
# from a trial or experiment readout. Lifts
# are relative (0.14 is up 14 percent) and
# intervals are (low, high) pairs on the same
# scale.
EFFECT_KEYS = (
    "start_lift",
    "start_lift_ci",
    "finish_lift",
    "finish_lift_ci",
)

PRIOR_ART_REGISTRY = (
    {
        "name": (
            "Coding agents in the social "
            "sciences (Lyttelton, Massenkoff, "
            "and Wilmers)"),
        "source": (
            "The Anthropic Institute Working "
            "Paper No. 2026-03, abstract "
            "verified on anthropic.com "
            "2026-12-29"),
        "date": "2026-12",
        "owns": (
            "the randomized sustained-access "
            "trial: 400 treated and 560 control "
            "social scientists, more empirical "
            "projects started (about 14 percent "
            "more as reported) with no more "
            "papers finished (up 3.5 percent, "
            "95 percent interval -6.4 to "
            "+14.5 percent, not significant, "
            "as reported in coverage of the "
            "paper) and indistinguishable "
            "LLM-graded quality and effort"),
        "not_claimed": (
            "the trial, the start-versus-finish "
            "finding, and every number in the "
            "paper"),
    },
    {
        "name": "generic completion accounting",
        "source": (
            "mentoor.io outcome-metrics "
            "guidance and Digital Applied "
            "agentic workflow completion "
            "panel, accessed 2026-12-29"),
        "date": "2026-12-29",
        "owns": (
            "published completion-rate, "
            "abandonment, cost-per-completed-"
            "task, and time-to-done metrics "
            "for agent runs and workflows; "
            "neither anchors a start-versus-"
            "finish receipt to a control arm "
            "with lift significance, ranking "
            "flips, and headline conflation "
            "checks"),
        "not_claimed": (
            "those metrics and dashboards; "
            "vendor and guidance pages, not "
            "verified here"),
    },
    {
        "name": "adjacent project receipts",
        "source": "this project, DoneDrift and "
                  "CommitLedger queue items",
        "date": "2026-12-08",
        "owns": (
            "drift and commit-ledger auditing "
            "shapes adjacent to completion "
            "accounting"),
        "not_claimed": (
            "any claim that those receipts "
            "cover start-versus-finish "
            "accounting against a baseline"),
    },
)


def _check_id(label, value):
    if not isinstance(value, str) or not value:
        raise ValueError(
            "%s must be a non-empty string" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    return _check_bool(label, value)


def _check_number(label, value):
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number" % label)
    if value != value or value in (
            float("inf"), float("-inf")):
        raise ValueError(
            "%s must be finite" % label)
    return float(value)


def _check_optional_number(label, value):
    if value is None:
        return None
    return _check_number(label, value)


def _check_rate(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0.0 or value > 1.0:
        raise ValueError(
            "%s must be between 0 and 1" % label)
    return value


def _check_lift(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < -1.0:
        raise ValueError(
            "%s must be at least -1: a rate "
            "cannot fall by more than itself"
            % label)
    return value


def _check_ci(label, value):
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or (
            len(value) != 2):
        raise ValueError(
            "%s must be a (low, high) pair or "
            "None" % label)
    low = _check_lift(label + " low", value[0])
    high = _check_lift(label + " high", value[1])
    if low is None or high is None:
        raise ValueError(
            "%s bounds must be numbers" % label)
    if low > high:
        raise ValueError(
            "%s low bound exceeds high bound"
            % label)
    return (low, high)


class StartFinishRecord(object):
    """One project opportunity in one arm.

    started: work was begun. finished: work
    landed, or None when the finish label is
    missing. abandoned: work was dropped, or
    None when unlabeled. started_at,
    finished_at, last_activity_at: times in
    days on a shared clock, or None when not
    supplied. reopened: a finished project
    later reopened or needed rework, or None
    when unlabeled.
    """

    def __init__(self, project_id, arm_id, started,
                 finished=None, abandoned=None,
                 started_at=None, finished_at=None,
                 last_activity_at=None,
                 reopened=None):
        self.project_id = _check_id(
            "project_id", project_id)
        self.arm_id = _check_id("arm_id", arm_id)
        label = "project %s arm %s" % (
            project_id, arm_id)
        self.started = _check_bool(
            label + " started", started)
        self.finished = _check_optional_bool(
            label + " finished", finished)
        self.abandoned = _check_optional_bool(
            label + " abandoned", abandoned)
        self.started_at = _check_optional_number(
            label + " started_at", started_at)
        self.finished_at = _check_optional_number(
            label + " finished_at", finished_at)
        self.last_activity_at = (
            _check_optional_number(
                label + " last_activity_at",
                last_activity_at))
        self.reopened = _check_optional_bool(
            label + " reopened", reopened)
        if not self.started:
            for field in ("finished", "abandoned",
                          "reopened"):
                if getattr(self, field):
                    raise ValueError(
                        "%s: %s without a start is "
                        "incoherent" % (label, field))
            for field in ("started_at",
                          "finished_at",
                          "last_activity_at"):
                if getattr(self, field) is not None:
                    raise ValueError(
                        "%s: %s without a start is "
                        "incoherent" % (label, field))
        if self.finished and self.abandoned:
            raise ValueError(
                "%s: finished and abandoned are "
                "both true" % label)
        if self.reopened and not self.finished:
            raise ValueError(
                "%s: reopened without a finish is "
                "incoherent" % label)
        if self.finished_at is not None and (
                not self.finished):
            raise ValueError(
                "%s: finished_at without a finish "
                "is incoherent" % label)
        if (self.started_at is not None
                and self.finished_at is not None
                and self.finished_at
                < self.started_at):
            raise ValueError(
                "%s: finished_at before "
                "started_at" % label)
        if (self.started_at is not None
                and self.last_activity_at
                is not None
                and self.last_activity_at
                < self.started_at):
            raise ValueError(
                "%s: last_activity_at before "
                "started_at" % label)


def _as_record(record):
    if isinstance(record, StartFinishRecord):
        return record
    if isinstance(record, dict):
        allowed = (
            "project_id", "arm_id", "started",
            "finished", "abandoned", "started_at",
            "finished_at", "last_activity_at",
            "reopened")
        unknown = sorted(
            set(record) - set(allowed))
        if unknown:
            raise ValueError(
                "unknown record fields: %s"
                % ", ".join(unknown))
        return StartFinishRecord(**record)
    raise ValueError(
        "record must be a StartFinishRecord or "
        "dict")


def _as_claimed(claimed):
    if claimed is None:
        return {}
    if not isinstance(claimed, dict):
        raise ValueError("claimed must be a dict")
    unknown = sorted(set(claimed) - set(CLAIM_KEYS))
    if unknown:
        raise ValueError(
            "unknown claim keys: %s"
            % ", ".join(unknown))
    out = {}
    for key, value in claimed.items():
        if key == "headline_label":
            if not isinstance(value, str) or (
                    not value):
                raise ValueError(
                    "headline_label must be a "
                    "non-empty string")
            normalised = value.strip().lower(
            ).replace(" ", "_").replace("-", "_")
            if normalised not in HEADLINE_LABELS:
                raise ValueError(
                    "unknown headline_label %r; "
                    "known labels: %s"
                    % (value, ", ".join(sorted(
                        HEADLINE_LABELS))))
            out[key] = normalised
        elif key in ("start_lift", "finish_lift"):
            out[key] = _check_lift(
                "claimed " + key, value)
        else:
            out[key] = _check_rate(
                "claimed " + key, value)
    if ("headline" in out
            and out["headline"] is not None
            and "headline_label" not in out):
        raise ValueError(
            "claimed headline needs a "
            "headline_label: an unlabelled "
            "headline cannot be checked for "
            "conflation")
    return out


def _as_effects(effects):
    if effects is None:
        return {}
    if not isinstance(effects, dict):
        raise ValueError("effects must be a dict")
    unknown = sorted(set(effects) - set(EFFECT_KEYS))
    if unknown:
        raise ValueError(
            "unknown effect keys: %s"
            % ", ".join(unknown))
    out = {}
    for key, value in effects.items():
        if key.endswith("_ci"):
            out[key] = _check_ci(
                "effects " + key, value)
        else:
            out[key] = _check_lift(
                "effects " + key, value)
    return out


class StartFinishRun(object):
    """A pool of project records across arms.

    baseline_arm names the control or baseline
    arm lifts are measured against; when not
    given, an arm named control is the
    baseline, else the first arm by name.
    as_of_day is the observation time in days
    for staleness; when not given, the latest
    timestamp in the pool is used, and zombie
    counting is unmeasured when the pool has
    no timestamps at all. stale_days is the
    zombie threshold.
    """

    def __init__(self, name, records, claimed=None,
                 effects=None, baseline_arm=None,
                 as_of_day=None,
                 stale_days=DEFAULT_STALE_DAYS,
                 synthetic=False):
        self.name = _check_id("name", name)
        self.records = [_as_record(r)
                        for r in records]
        if not self.records:
            raise ValueError(
                "run %s has no records" % name)
        seen = set()
        for record in self.records:
            key = (record.project_id, record.arm_id)
            if key in seen:
                raise ValueError(
                    "duplicate record for project "
                    "%s arm %s" % key)
            seen.add(key)
        self.claimed = _as_claimed(claimed)
        self.effects = _as_effects(effects)
        arms = sorted(set(
            r.arm_id for r in self.records))
        if baseline_arm is not None:
            baseline_arm = _check_id(
                "baseline_arm", baseline_arm)
            if baseline_arm not in arms:
                raise ValueError(
                    "baseline_arm %r is not an arm "
                    "in this run (%s)"
                    % (baseline_arm,
                       ", ".join(arms)))
        elif "control" in arms:
            baseline_arm = "control"
        else:
            baseline_arm = arms[0]
        self.baseline_arm = baseline_arm
        self.as_of_day = _check_optional_number(
            "as_of_day", as_of_day)
        stale_days = _check_number(
            "stale_days", stale_days)
        if stale_days < 0:
            raise ValueError(
                "stale_days must be at least 0")
        self.stale_days = stale_days
        self.synthetic = _check_bool(
            "synthetic", synthetic)


def _as_run(run):
    if isinstance(run, StartFinishRun):
        return run
    if isinstance(run, dict):
        return StartFinishRun(**run)
    raise ValueError(
        "run must be a StartFinishRun or dict")


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _lift(rate, baseline_rate):
    if rate is None or baseline_rate is None:
        return None
    if baseline_rate == 0.0:
        return None
    return (rate - baseline_rate) / baseline_rate


def _record_facts(record, as_of_day, stale_days):
    wip = bool(
        record.started
        and record.finished is False
        and record.abandoned is False)
    zombie = None
    if wip:
        reference = record.last_activity_at
        if reference is None:
            reference = record.started_at
        if reference is not None and (
                as_of_day is not None):
            zombie = (
                as_of_day - reference > stale_days)
    time_to_finish = None
    if (record.started_at is not None
            and record.finished_at is not None):
        time_to_finish = (
            record.finished_at - record.started_at)
    return {
        "project_id": record.project_id,
        "arm_id": record.arm_id,
        "started": record.started,
        "finished": record.finished,
        "abandoned": record.abandoned,
        "wip": wip,
        "zombie": zombie,
        "time_to_finish_days": time_to_finish,
        "reopened": record.reopened,
    }


def _quantile(sorted_values, fraction):
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = fraction * (len(sorted_values) - 1)
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return (sorted_values[lower] * (1.0 - weight)
            + sorted_values[upper] * weight)


def _subset_stats(records, as_of_day, stale_days):
    total = len(records)
    starts = [r for r in records if r.started]
    labeled_starts = [
        r for r in starts if r.finished is not None]
    finishes = [r for r in starts if r.finished]
    abandonment_labeled = [
        r for r in starts if r.abandoned is not None]
    abandoned = [r for r in starts if r.abandoned]
    wip = [
        r for r in starts
        if r.finished is False
        and r.abandoned is False]
    zombie_flags = [
        _record_facts(r, as_of_day, stale_days)[
            "zombie"]
        for r in wip]
    zombie_measured = [
        flag for flag in zombie_flags
        if flag is not None]
    zombies = sum(1 for flag in zombie_measured
                  if flag)
    reopen_labeled = [
        r for r in finishes if r.reopened is not None]
    reopened = [r for r in finishes if r.reopened]
    durations = sorted(
        r.finished_at - r.started_at
        for r in finishes
        if r.started_at is not None
        and r.finished_at is not None)
    return {
        "records": total,
        "projects": len(set(
            r.project_id for r in records)),
        "starts": len(starts),
        "start_rate": _rate(len(starts), total),
        "finishes": len(finishes),
        "finish_rate": _rate(len(finishes), total),
        "labeled_starts": len(labeled_starts),
        "unlabeled_starts": (
            len(starts) - len(labeled_starts)),
        "finish_unlabeled_share": _rate(
            len(starts) - len(labeled_starts),
            len(starts)),
        "completion_rate": _rate(
            len(finishes), len(labeled_starts)),
        "abandonment_labeled_starts": len(
            abandonment_labeled),
        "abandoned": len(abandoned),
        "abandonment_rate": _rate(
            len(abandoned), len(abandonment_labeled)),
        "wip": len(wip),
        "wip_share": _rate(len(wip), len(starts)),
        "zombie_measured_wip": len(zombie_measured),
        "zombies": zombies,
        "zombie_share": _rate(
            zombies, len(starts))
        if zombie_measured or not wip else None,
        "reopen_labeled_finishes": len(
            reopen_labeled),
        "reopened": len(reopened),
        "reopen_rate": _rate(
            len(reopened), len(reopen_labeled)),
        "time_to_finish_count": len(durations),
        "time_to_finish_mean_days": (
            sum(durations) / float(len(durations))
            if durations else None),
        "time_to_finish_median_days": _quantile(
            durations, 0.5),
        "time_to_finish_p90_days": _quantile(
            durations, 0.9),
        "time_to_finish_max_days": (
            durations[-1] if durations else None),
    }


def _arm_flips(records, by_arm):
    """Ranking flips between starts and finishes.

    A pair is testable only when both arms ran
    the same project set: a start rate over
    one pool against a finish rate over
    another is a pool difference, not a
    ranking. Both differences must clear the
    margin in opposite directions.
    """
    arm_ids = sorted(by_arm)
    projects = dict(
        (arm, set(
            r.project_id for r in records
            if r.arm_id == arm))
        for arm in arm_ids)
    flips = []
    untestable = []
    for index, arm_a in enumerate(arm_ids):
        for arm_b in arm_ids[index + 1:]:
            if projects[arm_a] != projects[arm_b]:
                untestable.append({
                    "arm_a": arm_a,
                    "arm_b": arm_b,
                    "reason": (
                        "project sets differ "
                        "(%d against %d projects)"
                        % (len(projects[arm_a]),
                           len(projects[arm_b]))),
                })
                continue
            stats_a = by_arm[arm_a]
            stats_b = by_arm[arm_b]
            start_diff = (
                stats_a["start_rate"]
                - stats_b["start_rate"])
            finish_diff = (
                stats_a["finish_rate"]
                - stats_b["finish_rate"])
            if (abs(start_diff) > FLIP_MARGIN
                    and abs(finish_diff) > FLIP_MARGIN
                    and (start_diff > 0)
                    != (finish_diff > 0)):
                flips.append({
                    "arm_a": arm_a,
                    "arm_b": arm_b,
                    "start_rate_a":
                        stats_a["start_rate"],
                    "start_rate_b":
                        stats_b["start_rate"],
                    "finish_rate_a":
                        stats_a["finish_rate"],
                    "finish_rate_b":
                        stats_b["finish_rate"],
                })
    return flips, untestable


def _as_of_day(run):
    if run.as_of_day is not None:
        return run.as_of_day
    stamps = []
    for record in run.records:
        for value in (record.started_at,
                      record.finished_at,
                      record.last_activity_at):
            if value is not None:
                stamps.append(value)
    if not stamps:
        return None
    return max(stamps)


def _stats(run):
    records = run.records
    as_of_day = _as_of_day(run)
    pooled = _subset_stats(
        records, as_of_day, run.stale_days)
    arm_ids = sorted(set(r.arm_id for r in records))
    by_arm = dict(
        (arm, _subset_stats(
            [r for r in records if r.arm_id == arm],
            as_of_day, run.stale_days))
        for arm in arm_ids)
    flips, untestable = _arm_flips(records, by_arm)
    baseline = by_arm[run.baseline_arm]
    lifts = {}
    for arm in arm_ids:
        if arm == run.baseline_arm:
            continue
        stats = by_arm[arm]
        start_lift = _lift(
            stats["start_rate"],
            baseline["start_rate"])
        finish_lift = _lift(
            stats["finish_rate"],
            baseline["finish_rate"])
        completion_delta = None
        if (stats["completion_rate"] is not None
                and baseline["completion_rate"]
                is not None):
            completion_delta = (
                stats["completion_rate"]
                - baseline["completion_rate"])
        lifts[arm] = {
            "arm": arm,
            "baseline_arm": run.baseline_arm,
            "start_lift": start_lift,
            "finish_lift": finish_lift,
            "divergence": (
                start_lift - finish_lift
                if start_lift is not None
                and finish_lift is not None
                else None),
            "completion_delta": completion_delta,
            "starts": stats["starts"],
            "baseline_starts": baseline["starts"],
            "finishes": stats["finishes"],
            "baseline_finishes":
                baseline["finishes"],
            "records": stats["records"],
            "baseline_records": baseline["records"],
        }
    pooled["arms"] = arm_ids
    pooled["baseline_arm"] = run.baseline_arm
    pooled["by_arm"] = by_arm
    pooled["lifts"] = lifts
    pooled["arm_flips"] = flips
    pooled["flip_untestable_pairs"] = untestable
    pooled["as_of_day"] = as_of_day
    pooled["stale_days"] = run.stale_days
    pooled["effects"] = dict(run.effects)
    return pooled


def _claim_checks(blocks, reviews, claimed, pooled):
    """Check claimed values against measured ones.

    Start, finish, and completion rates block
    when claimed over measured by more than
    tolerance. Abandonment blocks the other
    way: claiming fewer abandonments than
    measured. Lifts block when claimed over
    the measured lift of every non-baseline
    arm, and review when no lift was measured.
    A claim whose quantity was not measured is
    a coverage review, never a pass. The
    headline additionally gets the conflation
    check: matching a quantity it was not
    labelled as, while missing the one it
    was, blocks naming the matched quantity.
    """
    for key in _RATE_QUANTITIES:
        if key not in claimed:
            continue
        value = claimed[key]
        measured = pooled[key]
        if value is None:
            continue
        if measured is None:
            reviews.append(
                "claimed %s %.4f but %s was not "
                "measured in this pool: the claim "
                "is untestable here"
                % (key, value, key))
        elif value - measured > MAX_CLAIM_GAP:
            blocks.append(
                "claimed %s %.4f against measured "
                "%.4f: gap %.4f over %.2f"
                % (key, value, measured,
                   value - measured, MAX_CLAIM_GAP))
    if claimed.get("abandonment_rate") is not None:
        value = claimed["abandonment_rate"]
        measured = pooled["abandonment_rate"]
        if measured is None:
            reviews.append(
                "claimed abandonment_rate %.4f "
                "but abandonment rate is "
                "undefined in this pool: the "
                "claim is untestable here" % value)
        elif measured - value > MAX_CLAIM_GAP:
            blocks.append(
                "claimed abandonment_rate %.4f "
                "against measured %.4f: "
                "abandonments understated by "
                "%.4f over %.2f"
                % (value, measured,
                   measured - value, MAX_CLAIM_GAP))
    for key in ("start_lift", "finish_lift"):
        if claimed.get(key) is None:
            continue
        value = claimed[key]
        measured_lifts = [
            entry[key]
            for entry in pooled["lifts"].values()
            if entry[key] is not None]
        if not measured_lifts:
            reviews.append(
                "claimed %s %.4f but no %s was "
                "measured against baseline arm "
                "%s: the claim is untestable "
                "here"
                % (key, value, key,
                   pooled["baseline_arm"]))
        elif value - max(measured_lifts) > (
                MAX_CLAIM_GAP):
            blocks.append(
                "claimed %s %.4f against best "
                "measured %.4f: gap %.4f over "
                "%.2f"
                % (key, value, max(measured_lifts),
                   value - max(measured_lifts),
                   MAX_CLAIM_GAP))
    headline = claimed.get("headline")
    if headline is None:
        return
    label = claimed["headline_label"]
    promised = HEADLINE_LABELS[label]
    measured = pooled[promised]
    if measured is None:
        reviews.append(
            "headline %.4f labelled %s but %s "
            "was not measured in this pool: the "
            "claim is untestable here"
            % (headline, label, promised))
        return
    if promised == "abandonment_rate":
        gap = measured - headline
        if gap > MAX_CLAIM_GAP:
            blocks.append(
                "headline %.4f labelled %s "
                "against measured "
                "abandonment_rate %.4f: "
                "abandonments understated by "
                "%.4f over %.2f"
                % (headline, label, measured, gap,
                   MAX_CLAIM_GAP))
        return
    if headline - measured <= MAX_CLAIM_GAP:
        return
    matched = [
        key for key in _RATE_QUANTITIES
        if key != promised
        and pooled[key] is not None
        and abs(headline - pooled[key])
        <= MAX_CLAIM_GAP]
    if matched:
        blocks.append(
            "conflation: headline %.4f labelled "
            "%s matches %s (%s) within %.2f but "
            "measured %s is %.4f: the advertised "
            "quantity is not the measured one; "
            "starting is not finishing"
            % (headline, label,
               ", ".join(matched),
               ", ".join(
                   "%.4f" % pooled[key]
                   for key in matched),
               MAX_CLAIM_GAP, promised, measured))
    else:
        blocks.append(
            "headline %.4f labelled %s against "
            "measured %s %.4f: gap %.4f over "
            "%.2f"
            % (headline, label, promised, measured,
               headline - measured, MAX_CLAIM_GAP))


def _effect_checks(blocks, reviews, effects,
                   pooled):
    """Read significance off supplied intervals.

    The named finding needs a finish interval
    that includes zero beside a start effect
    that is established, either by its own
    interval excluding zero or by a large
    measured start lift. A finish interval
    that excludes zero on the upside beside a
    flat start interval is the opposite shape
    and is reported as a review so the reader
    sees finishes moved without starts. Point
    estimates without intervals are checked
    for divergence only.
    """
    if not effects:
        return
    start_ci = effects.get("start_lift_ci")
    finish_ci = effects.get("finish_lift_ci")
    start_point = effects.get("start_lift")
    finish_point = effects.get("finish_lift")
    measured_start_lifts = [
        entry["start_lift"]
        for entry in pooled["lifts"].values()
        if entry["start_lift"] is not None]
    large_measured_start = bool(
        measured_start_lifts
        and max(measured_start_lifts)
        >= MIN_LARGE_START_LIFT)
    start_established = bool(
        (start_ci is not None and start_ci[0] > 0)
        or large_measured_start
        or (start_point is not None
            and start_point >= MIN_LARGE_START_LIFT
            and start_ci is None))
    if finish_ci is not None:
        finish_includes_zero = (
            finish_ci[0] <= 0 <= finish_ci[1])
        if finish_includes_zero and (
                start_established):
            blocks.append(
                "starts without finishes: finish "
                "lift interval %.4f to %.4f "
                "includes zero while the start "
                "lift is established%s: more "
                "work was started and no more "
                "work finished"
                % (finish_ci[0], finish_ci[1],
                   (" (start interval %.4f to "
                    "%.4f excludes zero)"
                    % start_ci)
                   if start_ci is not None
                   and start_ci[0] > 0 else ""))
        elif finish_ci[1] < 0:
            blocks.append(
                "finish lift interval %.4f to "
                "%.4f is entirely below zero: "
                "finishes fell against baseline"
                % finish_ci)
        elif (not finish_includes_zero
                and start_ci is not None
                and start_ci[0] <= 0
                <= start_ci[1]):
            reviews.append(
                "finishes without starts: finish "
                "lift interval %.4f to %.4f "
                "excludes zero while start lift "
                "interval %.4f to %.4f includes "
                "zero"
                % (finish_ci[0], finish_ci[1],
                   start_ci[0], start_ci[1]))
    if (start_point is not None
            and finish_point is not None
            and finish_ci is None
            and start_point >= MIN_LARGE_START_LIFT):
        divergence = start_point - finish_point
        if divergence > MAX_DIVERGENCE_BLOCK:
            blocks.append(
                "supplied effect divergence %.4f "
                "over %.2f (start lift %.4f, "
                "finish lift %.4f, no intervals "
                "supplied)"
                % (divergence, MAX_DIVERGENCE_BLOCK,
                   start_point, finish_point))
        elif divergence > MAX_DIVERGENCE_REVIEW:
            reviews.append(
                "supplied effect divergence %.4f "
                "over %.2f (start lift %.4f, "
                "finish lift %.4f, no intervals "
                "supplied)"
                % (divergence, MAX_DIVERGENCE_REVIEW,
                   start_point, finish_point))


def audit_run(run):
    """Score one run and return the receipt.

    Verdict is BLOCK when any block fires, else
    REVIEW when any review fires, else READY.
    Blocks and reviews are plain strings naming
    the quantities and counts behind them, so a
    reader can re-check every line against the
    supplied records.
    """
    run = _as_run(run)
    pooled = _stats(run)
    blocks = []
    reviews = []

    # Coverage. Each missing shape is its own
    # review, because each leaves a different
    # quantity unmeasured or pooled over a
    # denominator that does not support it.
    if pooled["records"] < MIN_RECORDS:
        reviews.append(
            "%d records, below %d: rates over "
            "this pool move by whole projects"
            % (pooled["records"], MIN_RECORDS))
    if pooled["starts"] == 0:
        reviews.append(
            "no starts: completion and "
            "abandonment rates are undefined, "
            "not zero; finishing is untested")
    elif pooled["labeled_starts"] == 0:
        reviews.append(
            "no labeled starts: completion rate "
            "is undefined, not zero; finish "
            "labels are missing on all %d "
            "starts" % pooled["starts"])
    elif pooled["labeled_starts"] < (
            MIN_LABELED_STARTS):
        reviews.append(
            "%d labeled starts, below %d: the "
            "completion rate rests on too few "
            "labeled finishes"
            % (pooled["labeled_starts"],
               MIN_LABELED_STARTS))
    unlabeled = pooled["finish_unlabeled_share"]
    if unlabeled is not None and unlabeled > (
            MAX_FINISH_UNLABELED_REVIEW):
        reviews.append(
            "finish label missing on %.4f of "
            "starts (%d of %d): completion is "
            "signed only where it was labeled"
            % (unlabeled, pooled["unlabeled_starts"],
               pooled["starts"]))
    if pooled["wip"] and not pooled[
            "zombie_measured_wip"]:
        reviews.append(
            "%d work-in-progress starts carry no "
            "usable timestamps: zombie share is "
            "undefined, not zero"
            % pooled["wip"])
    if pooled["finishes"] and not pooled[
            "reopen_labeled_finishes"]:
        reviews.append(
            "reopen never labeled on %d "
            "finishes: reopen rate is "
            "unmeasured" % pooled["finishes"])
    if pooled["finishes"] and not pooled[
            "time_to_finish_count"]:
        reviews.append(
            "no finish carries both timestamps: "
            "time to finish is unmeasured")
    for pair in pooled["flip_untestable_pairs"]:
        reviews.append(
            "arm pair %s / %s untestable for "
            "ranking flips: %s"
            % (pair["arm_a"], pair["arm_b"],
               pair["reason"]))

    # Completion bars. Completion, abandonment,
    # zombie share, and reopen rate carry
    # separate bars because they are separate
    # failures: not finishing, dropping work,
    # letting it rot, and finishing too early.
    completion = pooled["completion_rate"]
    if completion is not None and completion < (
            MIN_COMPLETION_BLOCK):
        blocks.append(
            "completion rate %.4f below %.2f "
            "(%d finishes of %d labeled "
            "starts): most started work never "
            "finishes"
            % (completion, MIN_COMPLETION_BLOCK,
               pooled["finishes"],
               pooled["labeled_starts"]))
    elif completion is not None and completion < (
            MIN_COMPLETION_REVIEW):
        reviews.append(
            "completion rate %.4f below %.2f "
            "(%d finishes of %d labeled starts)"
            % (completion, MIN_COMPLETION_REVIEW,
               pooled["finishes"],
               pooled["labeled_starts"]))
    abandonment = pooled["abandonment_rate"]
    if abandonment is not None and abandonment > (
            MAX_ABANDONMENT_BLOCK):
        blocks.append(
            "abandonment rate %.4f over %.2f "
            "(%d of %d labeled starts): work "
            "is started to be dropped"
            % (abandonment, MAX_ABANDONMENT_BLOCK,
               pooled["abandoned"],
               pooled["abandonment_labeled_starts"]))
    elif abandonment is not None and (
            abandonment > MAX_ABANDONMENT_REVIEW):
        reviews.append(
            "abandonment rate %.4f over %.2f "
            "(%d of %d labeled starts)"
            % (abandonment, MAX_ABANDONMENT_REVIEW,
               pooled["abandoned"],
               pooled["abandonment_labeled_starts"]))
    zombie = pooled["zombie_share"]
    if zombie is not None and zombie > (
            MAX_ZOMBIE_BLOCK):
        blocks.append(
            "zombie share %.4f over %.2f (%d "
            "stale unfinished starts of %d "
            "starts, stale past %.0f days): "
            "the start count is carrying dead "
            "work"
            % (zombie, MAX_ZOMBIE_BLOCK,
               pooled["zombies"], pooled["starts"],
               pooled["stale_days"]))
    elif zombie is not None and zombie > (
            MAX_ZOMBIE_REVIEW):
        reviews.append(
            "zombie share %.4f over %.2f (%d "
            "of %d starts)"
            % (zombie, MAX_ZOMBIE_REVIEW,
               pooled["zombies"], pooled["starts"]))
    wip_share = pooled["wip_share"]
    if wip_share is not None and wip_share > (
            MAX_WIP_REVIEW):
        reviews.append(
            "work-in-progress share %.4f over "
            "%.2f (%d of %d starts still "
            "open): the window closed on "
            "mostly unfinished work"
            % (wip_share, MAX_WIP_REVIEW,
               pooled["wip"], pooled["starts"]))
    reopen = pooled["reopen_rate"]
    if reopen is not None and reopen > (
            MAX_REOPEN_BLOCK):
        blocks.append(
            "reopen rate %.4f over %.2f (%d "
            "of %d labeled finishes): "
            "finishes are being counted "
            "before the work is done"
            % (reopen, MAX_REOPEN_BLOCK,
               pooled["reopened"],
               pooled["reopen_labeled_finishes"]))
    elif reopen is not None and reopen > (
            MAX_REOPEN_REVIEW):
        reviews.append(
            "reopen rate %.4f over %.2f (%d "
            "of %d labeled finishes)"
            % (reopen, MAX_REOPEN_REVIEW,
               pooled["reopened"],
               pooled["reopen_labeled_finishes"]))

    # Lift divergence per non-baseline arm.
    # Starts up with finishes flat is the
    # finding this receipt exists to name, so
    # it blocks on measured lifts alone; the
    # interval check below can block on
    # significance even when point lifts are
    # closer.
    for arm in sorted(pooled["lifts"]):
        entry = pooled["lifts"][arm]
        start_lift = entry["start_lift"]
        finish_lift = entry["finish_lift"]
        divergence = entry["divergence"]
        if (start_lift is None
                or finish_lift is None
                or divergence is None):
            if entry["baseline_starts"] == 0 or (
                    entry["baseline_finishes"] == 0):
                reviews.append(
                    "lift for arm %s undefined "
                    "against baseline %s (baseline "
                    "starts %d, finishes %d): a "
                    "relative lift over a zero "
                    "baseline does not exist"
                    % (arm, entry["baseline_arm"],
                       entry["baseline_starts"],
                       entry["baseline_finishes"]))
            continue
        if start_lift < MIN_LARGE_START_LIFT:
            continue
        if divergence > MAX_DIVERGENCE_BLOCK:
            blocks.append(
                "starts without finishes in arm "
                "%s against baseline %s: start "
                "lift %.4f (%d starts of %d "
                "against %d of %d) but finish "
                "lift %.4f (%d finishes against "
                "%d), divergence %.4f over "
                "%.2f"
                % (arm, entry["baseline_arm"],
                   start_lift, entry["starts"],
                   entry["records"],
                   entry["baseline_starts"],
                   entry["baseline_records"],
                   finish_lift, entry["finishes"],
                   entry["baseline_finishes"],
                   divergence,
                   MAX_DIVERGENCE_BLOCK))
        elif divergence > MAX_DIVERGENCE_REVIEW:
            reviews.append(
                "start-finish divergence in arm "
                "%s against baseline %s: start "
                "lift %.4f, finish lift %.4f, "
                "divergence %.4f over %.2f"
                % (arm, entry["baseline_arm"],
                   start_lift, finish_lift,
                   divergence,
                   MAX_DIVERGENCE_REVIEW))

    # Ranking flips block: whichever arm a
    # headline crowns on starts, finishes crown
    # the other arm.
    for flip in pooled["arm_flips"]:
        blocks.append(
            "arm ranking flip: %s beats %s on "
            "one end of the pipeline and loses "
            "on the other (start rate %.4f "
            "against %.4f, finish rate %.4f "
            "against %.4f): no single headline "
            "ranking survives both quantities"
            % (flip["arm_a"], flip["arm_b"],
               flip["start_rate_a"],
               flip["start_rate_b"],
               flip["finish_rate_a"],
               flip["finish_rate_b"]))

    _effect_checks(
        blocks, reviews, run.effects, pooled)
    _claim_checks(
        blocks, reviews, run.claimed, pooled)

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    return {
        "name": run.name,
        "verdict": verdict,
        "synthetic": run.synthetic,
        "claimed": dict(run.claimed),
        "effects": dict(run.effects),
        "pooled": pooled,
        "by_record": [
            _record_facts(
                r, pooled["as_of_day"],
                run.stale_days)
            for r in run.records],
        "blocks": blocks,
        "reviews": reviews,
        "prior_art": PRIOR_ART_REGISTRY,
    }


def _pool_signature(run):
    return (
        tuple(sorted(set(
            r.project_id for r in run.records))),
        tuple(sorted(set(
            r.arm_id for r in run.records))),
    )


def _pool_mismatches(run, base):
    reasons = []
    mine_projects = sorted(set(
        r.project_id for r in run.records))
    base_projects = sorted(set(
        r.project_id for r in base.records))
    if mine_projects != base_projects:
        reasons.append("project set differs")
    mine_arms = sorted(set(
        r.arm_id for r in run.records))
    base_arms = sorted(set(
        r.arm_id for r in base.records))
    if mine_arms != base_arms:
        reasons.append(
            "arm set differs (%s against %s)"
            % (", ".join(mine_arms),
               ", ".join(base_arms)))
    return reasons


def compare_runs(runs, baseline=None):
    """Delta each run against a baseline run.

    Deltas are withheld when the pools do not
    match on project set and arm set: a finish
    rate over one pool minus a finish rate
    over another is a pool difference wearing
    a completion costume.
    """
    runs = [_as_run(r) for r in runs]
    if not runs:
        return []
    base = _as_run(baseline) if baseline is not None \
        else runs[0]
    base_receipt = audit_run(base)
    base_sig = _pool_signature(base)
    out = []
    for run in runs:
        receipt = audit_run(run)
        entry = {
            "name": run.name,
            "verdict": receipt["verdict"],
            "baseline": base.name,
            "pool_match": (
                _pool_signature(run) == base_sig),
            "pool_mismatches": _pool_mismatches(
                run, base),
            "deltas": None,
        }
        if entry["pool_match"]:
            deltas = {}
            for key in (
                    "start_rate",
                    "finish_rate",
                    "completion_rate",
                    "abandonment_rate",
                    "zombie_share",
                    "reopen_rate"):
                mine = receipt["pooled"][key]
                theirs = base_receipt["pooled"][key]
                if mine is None or theirs is None:
                    deltas[key] = None
                else:
                    deltas[key] = mine - theirs
            entry["deltas"] = deltas
        out.append(entry)
    return out


def rank_by_finishes(runs=None):
    """Rank runs by finishes, worst last.

    Order is finish rate descending, then
    completion rate descending, then
    abandonment rate ascending, so an arm that
    starts everything and finishes little
    cannot outrank one that lands its work.
    Unmeasured quantities sort as worst on
    that axis, because untested is not
    finished.
    """
    if runs is None:
        runs = reference_arms()
    receipts = [audit_run(r) for r in runs]

    def key(receipt):
        pooled = receipt["pooled"]
        finish = pooled["finish_rate"]
        completion = pooled["completion_rate"]
        abandonment = pooled["abandonment_rate"]
        return (
            -(0.0 if finish is None else finish),
            -(0.0 if completion is None
              else completion),
            1.0 if abandonment is None
            else abandonment,
            receipt["name"],
        )

    receipts.sort(key=key)
    return receipts


def _arm_records(arm_id, projects, starts,
                 finishes, abandoned=0, zombies=0,
                 unlabeled=0, reopened=0,
                 finish_day=10.0):
    """Expand round counts into records.

    Projects are numbered from one. The first
    starts projects are started on day zero.
    Of those, the first finishes finish on
    finish_day, the next abandoned are
    abandoned, the next zombies are stale work
    in progress (last activity day one), the
    next unlabeled carry no finish or
    abandonment label, and the rest are active
    work in progress (last activity day 55).
    The first reopened finishes reopened.
    Every other finish is labeled not
    reopened. Counts are listed per arm so
    every rate can be checked by hand.
    """
    records = []
    for index in range(projects):
        project_id = "project-%03d" % (index + 1)
        if index >= starts:
            records.append(StartFinishRecord(
                project_id, arm_id, started=False))
            continue
        slot = index
        if slot < finishes:
            records.append(StartFinishRecord(
                project_id, arm_id, started=True,
                finished=True, abandoned=False,
                started_at=0.0,
                finished_at=finish_day,
                last_activity_at=finish_day,
                reopened=slot < reopened))
        elif slot < finishes + abandoned:
            records.append(StartFinishRecord(
                project_id, arm_id, started=True,
                finished=False, abandoned=True,
                started_at=0.0,
                last_activity_at=5.0))
        elif slot < finishes + abandoned + zombies:
            records.append(StartFinishRecord(
                project_id, arm_id, started=True,
                finished=False, abandoned=False,
                started_at=0.0,
                last_activity_at=1.0))
        elif slot < (finishes + abandoned
                     + zombies + unlabeled):
            records.append(StartFinishRecord(
                project_id, arm_id, started=True,
                finished=None, abandoned=None,
                started_at=0.0,
                last_activity_at=55.0))
        else:
            records.append(StartFinishRecord(
                project_id, arm_id, started=True,
                finished=False, abandoned=False,
                started_at=0.0,
                last_activity_at=55.0))
    return records


def reference_arms():
    """Deterministic synthetic reference arms.

    Round counts, labelled synthetic. They
    model shapes for testing the receipt, not
    any model, team, or trial. Observation day
    is 60 and the stale threshold is the
    default 30 days, so zombie slots (last
    activity day one) are stale and active
    work in progress (day 55) is not.
    """
    arms = []

    # Clean treated arm: starts up 12.5 percent
    # relative, finishes up about 13.9 percent,
    # so finishes keep pace. Honest headline.
    arms.append(StartFinishRun(
        "clean_ready",
        _arm_records(
            "control", 50, starts=40, finishes=36,
            abandoned=2, reopened=1)
        + _arm_records(
            "treated", 50, starts=45, finishes=41,
            abandoned=2, reopened=1),
        claimed={
            "start_rate": 0.85,
            "finish_rate": 0.77,
            "headline": 0.77,
            "headline_label": "productivity",
        },
        as_of_day=60.0, synthetic=True))

    # The trial shape: starts up 14 percent
    # relative, finishes up 2.5 percent on
    # counts, with supplied effect intervals
    # mirroring the credited paper's reported
    # shape (finish interval includes zero).
    arms.append(StartFinishRun(
        "starts_without_finishes",
        _arm_records(
            "control", 100, starts=50,
            finishes=40, abandoned=5)
        + _arm_records(
            "treated", 100, starts=57,
            finishes=41, abandoned=5),
        effects={
            "start_lift": 0.14,
            "finish_lift": 0.035,
            "finish_lift_ci": (-0.064, 0.145),
        },
        as_of_day=60.0, synthetic=True))

    # Abandonment-heavy single arm.
    arms.append(StartFinishRun(
        "abandonment_heavy",
        _arm_records(
            "agent", 50, starts=45, finishes=20,
            abandoned=20),
        as_of_day=60.0, synthetic=True))

    # Zombie work in progress: finishes land,
    # but a block of starts rots stale.
    arms.append(StartFinishRun(
        "zombie_wip",
        _arm_records(
            "agent", 50, starts=45, finishes=30,
            abandoned=1, zombies=12),
        as_of_day=60.0, synthetic=True))

    # Ranking flip: arm-a starts more and
    # finishes less than arm-b on the same
    # projects.
    arms.append(StartFinishRun(
        "arm_ranking_flip",
        _arm_records(
            "arm-a", 50, starts=48, finishes=30,
            abandoned=2)
        + _arm_records(
            "arm-b", 50, starts=40, finishes=36,
            abandoned=2),
        as_of_day=60.0, synthetic=True))

    # Inflated headline: productivity claimed
    # at the start rate.
    arms.append(StartFinishRun(
        "inflated_headline",
        _arm_records(
            "agent", 50, starts=45, finishes=30,
            abandoned=5),
        claimed={
            "headline": 0.90,
            "headline_label": "productivity",
        },
        as_of_day=60.0, synthetic=True))

    # Small pool: clean shape, too few records
    # and labeled starts to sign.
    arms.append(StartFinishRun(
        "small_pool",
        _arm_records(
            "agent", 10, starts=9, finishes=8),
        as_of_day=60.0, synthetic=True))

    # Missing finish labels on half the starts:
    # completion is signed only where labeled.
    arms.append(StartFinishRun(
        "missing_finish_labels",
        _arm_records(
            "agent", 50, starts=40, finishes=20,
            unlabeled=20),
        as_of_day=60.0, synthetic=True))

    return arms
