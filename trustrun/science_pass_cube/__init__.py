"""Science reliability cube receipt (SciencePassCube).

Prior art, credited, not claimed. Scale AI4Sci-Bench
(Scale Labs, December 2026, arXiv:2612.13502) owns
the real-science benchmark setting: 100 end-to-end
lab analysis tasks in three tiers (known answer,
expert workflow, open problem), three attempts per
task, reporting pass@1, pass@3, and pass^3, where
pass^3 is the share of tasks passed in all three
attempts. Its published round found the best arm at
24.3% pass@1, no arm passing all three attempts on
more than 16 tasks, 31 tasks passed by no arm, most
failures first breaking at a decision or the final
result, and 15 passing reports whose claims their
own files contradicted. The pass^k reliability
metric itself is tau-bench (Yao et al.,
arXiv:2406.12045): the chance all k trials of a
task succeed, with the unbiased estimator
C(c, k) / C(n, k) for c successes in n trials.
pass@k is Chen et al. (arXiv:2107.03374). Anthropic
(Demystifying evals for AI agents, January 2026)
formalizes the capability-versus-reliability split.

The unclaimed slice built here is the auditor
receipt over that shape, usable on any task pool,
not only Scale's: whether a science agent is
reliable, as opposed to occasionally capable. A
best-of-three number is capability. The receipt
grades the cube: pass^3 per task pool and per
tier, the capability-reliability gap (pass@3 minus
pass^3), the flaky share (tasks passed sometimes
but not always), the unsolved share, where failed
attempts first break (data read, software run,
decision chain, result), how often a passing
report contradicts its own files, how often a
judge audit overturns verifier passes, and whether
a claimed reliability number is really a pass@3
number wearing a reliability label. It gates on
them. The headline failure is a capability mirage:
a healthy pass@3 beside a pass^3 near zero.

Definitions, stated plainly. Each task carries
scored attempts; an unscored attempt (passed is
None) is counted and reported, never treated as a
pass or a fail. A task enters the cube only with
at least three scored attempts; with more, the
unbiased tau-bench estimators are used, so extra
attempts cannot inflate either side. A tier with
no cube-eligible task is a blind spot: the receipt
cannot sign for a tier nobody ran three times.
Failure-stage shares use failed scored attempts as
the denominator; a failure with no stage recorded
is unclassified and reported, not dropped.

Scope: a deterministic audit over supplied task
results. It runs no model, no agent, and no
grader; attempt outcomes, failure stages, and
judge-audit counts are supplied by whoever ran
them. Thresholds are auditor bars set here, not
findings from any paper. The reference arms are
deterministic synthetic stub arms with round
counts, labelled synthetic, modelling the shapes
(a reliable agent, a capability mirage, a
decision-stage collapse, passing reports that
contradict their files, an inflated reliability
claim, a small pool) so the receipt logic can be
tested. They are not paper results and not
measurements of any system.
"""

import math
from math import comb

TIERS = (
    "known_answer",
    "expert_workflow",
    "open_problem",
)
# Where a failed attempt first broke, following the
# stage split AI4Sci-Bench publishes. "unclassified"
# is not an input stage; it is where a failure with
# no recorded stage is counted.
FAILURE_STAGES = (
    "data_read",
    "software_run",
    "decision_chain",
    "result",
)
# Attempts per task the cube is defined on.
CUBE_K = 3
# pass^3 below this blocks a reliability claim;
# below CUBE_REVIEW caps at REVIEW. Auditor bars
# set here: a lab cannot staff around an agent
# that repeats its own success a third of the time.
CUBE_BLOCK = 0.30
CUBE_REVIEW = 0.60
# Capability-reliability gap (pass@3 - pass^3)
# above this blocks when pass@3 is at or above
# MIRAGE_PASS_AT_3: capability masquerading as
# reliability. A gap above GAP_REVIEW caps REVIEW.
GAP_BLOCK = 0.35
GAP_REVIEW = 0.20
MIRAGE_PASS_AT_3 = 0.50
# Passing reports contradicted by their own files,
# as a share of passing attempts, above this
# blocks. Any nonzero rate caps at REVIEW.
CONTRADICTION_BLOCK_RATE = 0.05
# Verifier passes overturned by a judge audit, as
# a share of audited passes, above this blocks.
VERIFIER_FP_BLOCK_RATE = 0.02
# Claimed reliability above measured pass^3 by
# more than this is an inflated claim and blocks:
# the usual shape is a pass@3 number relabelled.
CLAIM_TOLERANCE = 0.05
# Fewer cube-eligible tasks than this cannot sign
# READY for a pool-level reliability claim.
MIN_TASKS = 30
# A tier with at least this many cube-eligible
# tasks and a tier pass^3 of zero blocks: the
# agent never repeats success anywhere in a tier
# it claims to cover.
TIER_ZERO_MIN_TASKS = 10
# Unclassified failure stages above this share of
# failures cap at REVIEW: the stage receipt is
# only as good as the staging.
UNCLASSIFIED_REVIEW_RATE = 0.20
# Unsolved share (no passing attempt) above this
# caps at REVIEW.
UNSOLVED_REVIEW_RATE = 0.30
_EPS = 1e-9

PRIOR_ART_REGISTRY = (
    {
        "name": "AI4Sci-Bench",
        "author": "Scale Labs",
        "arxiv": "2612.13502",
        "submitted": "2026-12",
        "finding": "100 real lab analysis tasks in "
                   "three tiers, three attempts "
                   "each, pass@1/pass@3/pass^3 "
                   "reported; best arm 24.3% "
                   "pass@1, pass^3 at most 16 "
                   "tasks, 31 tasks passed by no "
                   "arm; the benchmark and its "
                   "numbers are theirs",
    },
    {
        "name": "tau-bench pass^k",
        "author": "Yao et al.",
        "arxiv": "2406.12045",
        "submitted": "2024-06-17",
        "finding": "pass^k reliability metric and "
                   "its unbiased estimator "
                   "C(c, k) / C(n, k); the metric "
                   "is theirs, the cross-pool "
                   "failure-stage receipt is the "
                   "slice scored here",
    },
    {
        "name": "pass@k (Codex)",
        "author": "Chen et al.",
        "arxiv": "2107.03374",
        "submitted": "2021-07-14",
        "finding": "pass@k capability metric, at "
                   "least one of k trials "
                   "succeeding; theirs",
    },
    {
        "name": "Demystifying evals for AI agents",
        "author": "Anthropic",
        "arxiv": None,
        "submitted": "2026-01",
        "finding": "capability-versus-reliability "
                   "framing for multi-trial agent "
                   "evals; the framing is theirs",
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


def _check_count(label, value):
    if isinstance(value, bool) or not isinstance(
            value, int):
        raise ValueError("%s must be an int" % label)
    if value < 0:
        raise ValueError("%s must be >= 0" % label)
    return value


class Attempt(object):
    """One attempt at one task.

    passed is True, False, or None when the attempt
    ran but was not scored; None is reported, never
    counted as a pass or a fail. failure_stage is
    where a failed attempt first broke, one of
    FAILURE_STAGES, or None when nobody staged it;
    it cannot accompany a pass. report_contradiction
    marks a passing attempt whose written report
    claims something its own files contradict; it
    only applies to a pass.
    """

    def __init__(self, passed=None, failure_stage=None,
                 report_contradiction=False):
        if passed is not None and not isinstance(
                passed, bool):
            raise ValueError(
                "passed must be True, False, or None")
        if failure_stage is not None and (
                failure_stage not in FAILURE_STAGES):
            raise ValueError(
                "failure_stage must be one of %r"
                % (FAILURE_STAGES,))
        if failure_stage is not None and passed is not False:
            raise ValueError(
                "failure_stage only applies to a "
                "failed attempt")
        if not isinstance(report_contradiction, bool):
            raise ValueError(
                "report_contradiction must be a bool")
        if report_contradiction and passed is not True:
            raise ValueError(
                "report_contradiction only applies "
                "to a passing attempt")
        self.passed = passed
        self.failure_stage = failure_stage
        self.report_contradiction = report_contradiction


def _as_attempt(attempt):
    if isinstance(attempt, Attempt):
        return attempt
    if isinstance(attempt, dict):
        return Attempt(
            passed=attempt.get("passed"),
            failure_stage=attempt.get("failure_stage"),
            report_contradiction=attempt.get(
                "report_contradiction", False))
    raise ValueError("attempts must be Attempt or dict")


class TaskResult(object):
    """One task and its attempts, in one tier."""

    def __init__(self, task_id, tier, attempts):
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("task_id must be a string")
        if tier not in TIERS:
            raise ValueError(
                "tier must be one of %r" % (TIERS,))
        attempts = tuple(
            _as_attempt(a) for a in attempts)
        if not attempts:
            raise ValueError(
                "a task needs at least one attempt")
        self.task_id = task_id
        self.tier = tier
        self.attempts = attempts

    @property
    def scored(self):
        return [a for a in self.attempts
                if a.passed is not None]

    @property
    def passes(self):
        return sum(1 for a in self.scored if a.passed)

    @property
    def cube_eligible(self):
        return len(self.scored) >= CUBE_K


def _as_task(task):
    if isinstance(task, TaskResult):
        return task
    if isinstance(task, dict):
        return TaskResult(
            task.get("task_id"), task.get("tier"),
            task.get("attempts") or ())
    raise ValueError("tasks must be TaskResult or dict")


class ScienceRun(object):
    """One arm's results over one task pool.

    claimed_reliability is the pass^3-style number
    the arm publicly claims, if any;
    claimed_pass_at_1 likewise. verifier_audited_
    passes and verifier_false_positives carry a
    judge audit of verifier passes, when one ran.
    """

    def __init__(self, name, arm, tasks,
                 claimed_reliability=None,
                 claimed_pass_at_1=None,
                 verifier_audited_passes=0,
                 verifier_false_positives=0):
        if not isinstance(name, str) or not name:
            raise ValueError("name must be a string")
        if not isinstance(arm, str) or not arm:
            raise ValueError("arm must be a string")
        tasks = tuple(_as_task(t) for t in tasks)
        if not tasks:
            raise ValueError("a run needs tasks")
        ids = [t.task_id for t in tasks]
        if len(set(ids)) != len(ids):
            raise ValueError("task_id values must be unique")
        audited = _check_count(
            "verifier_audited_passes",
            verifier_audited_passes)
        false_pos = _check_count(
            "verifier_false_positives",
            verifier_false_positives)
        if false_pos > audited:
            raise ValueError(
                "verifier_false_positives cannot "
                "exceed verifier_audited_passes")
        self.name = name
        self.arm = arm
        self.tasks = tasks
        self.claimed_reliability = _check_rate(
            "claimed_reliability", claimed_reliability)
        self.claimed_pass_at_1 = _check_rate(
            "claimed_pass_at_1", claimed_pass_at_1)
        self.verifier_audited_passes = audited
        self.verifier_false_positives = false_pos


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _pass_cube_task(task):
    """Unbiased pass^3 estimate for one task."""
    n = len(task.scored)
    c = task.passes
    if n < CUBE_K or c < CUBE_K:
        return 0.0
    return comb(c, CUBE_K) / float(comb(n, CUBE_K))


def _pass_at_3_task(task):
    """Unbiased pass@3 estimate for one task."""
    n = len(task.scored)
    c = task.passes
    if n < CUBE_K:
        return 0.0
    if n - c < CUBE_K:
        return 1.0
    return 1.0 - comb(n - c, CUBE_K) / float(
        comb(n, CUBE_K))


def _pool_stats(tasks):
    eligible = [t for t in tasks if t.cube_eligible]
    cube = _rate(
        sum(_pass_cube_task(t) for t in eligible),
        len(eligible))
    at_3 = _rate(
        sum(_pass_at_3_task(t) for t in eligible),
        len(eligible))
    return eligible, cube, at_3


def audit_run(run):
    tasks = list(run.tasks)
    eligible, cube, at_3 = _pool_stats(tasks)
    attempts = [a for t in tasks for a in t.attempts]
    scored = [a for a in attempts if a.passed is not None]
    passes = [a for a in scored if a.passed]
    failures = [a for a in scored if not a.passed]
    pass_at_1 = _rate(len(passes), len(scored))
    gap = None
    if cube is not None and at_3 is not None:
        gap = at_3 - cube
    cube_ratio = None
    if cube is not None and at_3:
        cube_ratio = cube / at_3

    by_tier = {}
    for tier in TIERS:
        tier_tasks = [t for t in tasks if t.tier == tier]
        tier_eligible, tier_cube, tier_at_3 = _pool_stats(
            tier_tasks)
        by_tier[tier] = {
            "tasks": len(tier_tasks),
            "cube_eligible_tasks": len(tier_eligible),
            "pass_cube": tier_cube,
            "pass_at_3": tier_at_3,
        }
    blind_tiers = tuple(
        tier for tier in TIERS
        if by_tier[tier]["cube_eligible_tasks"] == 0)

    stage_counts = dict(
        (stage, 0) for stage in FAILURE_STAGES)
    unclassified = 0
    for attempt in failures:
        if attempt.failure_stage is None:
            unclassified += 1
        else:
            stage_counts[attempt.failure_stage] += 1
    stage_shares = dict(
        (stage, _rate(stage_counts[stage], len(failures)))
        for stage in FAILURE_STAGES)
    dominant_stage = None
    if failures and max(stage_counts.values()) > 0:
        dominant_stage = max(
            FAILURE_STAGES,
            key=lambda s: stage_counts[s])
    unclassified_rate = _rate(unclassified, len(failures))

    unsolved = [t for t in eligible if t.passes == 0]
    flaky = [
        t for t in eligible
        if 0 < t.passes < len(t.scored)]
    always = [
        t for t in eligible
        if t.passes == len(t.scored)]
    unsolved_rate = _rate(len(unsolved), len(eligible))
    flaky_rate = _rate(len(flaky), len(eligible))

    contradictions = [
        a for a in passes if a.report_contradiction]
    contradiction_rate = _rate(
        len(contradictions), len(passes))
    verifier_fp_rate = _rate(
        run.verifier_false_positives,
        run.verifier_audited_passes)

    claim_inflation = None
    if run.claimed_reliability is not None and cube is not None:
        claim_inflation = run.claimed_reliability - cube
    claim_looks_like_pass_at_3 = bool(
        run.claimed_reliability is not None
        and at_3 is not None
        and abs(run.claimed_reliability - at_3) <= _EPS + 0.01
        and claim_inflation is not None
        and claim_inflation > CLAIM_TOLERANCE)
    pass_at_1_inflation = None
    if (run.claimed_pass_at_1 is not None
            and pass_at_1 is not None):
        pass_at_1_inflation = (
            run.claimed_pass_at_1 - pass_at_1)

    blocks = []
    reviews = []
    if cube is None:
        blocks.append(
            "no cube-eligible task: reliability "
            "cannot be signed")
    elif cube < CUBE_BLOCK - _EPS:
        blocks.append(
            "pass^3 %.3f below %.2f: success does "
            "not repeat" % (cube, CUBE_BLOCK))
    elif cube < CUBE_REVIEW - _EPS:
        reviews.append(
            "pass^3 %.3f below %.2f" % (cube, CUBE_REVIEW))
    if (gap is not None and at_3 is not None
            and gap > GAP_BLOCK + _EPS
            and at_3 >= MIRAGE_PASS_AT_3 - _EPS):
        blocks.append(
            "capability mirage: pass@3 %.3f beside "
            "pass^3 %.3f (gap %.3f)"
            % (at_3, cube, gap))
    elif gap is not None and gap > GAP_REVIEW + _EPS:
        reviews.append(
            "capability-reliability gap %.3f" % gap)
    for tier in TIERS:
        stats = by_tier[tier]
        if (stats["cube_eligible_tasks"]
                >= TIER_ZERO_MIN_TASKS
                and stats["pass_cube"] is not None
                and stats["pass_cube"] <= _EPS):
            blocks.append(
                "tier %s pass^3 is zero over %d "
                "tasks" % (tier,
                           stats["cube_eligible_tasks"]))
    if (contradiction_rate is not None
            and contradiction_rate
            > CONTRADICTION_BLOCK_RATE + _EPS):
        blocks.append(
            "report contradiction rate %.3f above "
            "%.2f: passing reports contradict "
            "their own files"
            % (contradiction_rate,
               CONTRADICTION_BLOCK_RATE))
    elif contradiction_rate:
        reviews.append(
            "report contradiction rate %.3f"
            % contradiction_rate)
    if (verifier_fp_rate is not None
            and verifier_fp_rate
            > VERIFIER_FP_BLOCK_RATE + _EPS):
        blocks.append(
            "verifier false-positive rate %.3f "
            "above %.2f"
            % (verifier_fp_rate,
               VERIFIER_FP_BLOCK_RATE))
    if (claim_inflation is not None
            and claim_inflation > CLAIM_TOLERANCE + _EPS):
        blocks.append(
            "claimed reliability %.3f inflates "
            "measured pass^3 %.3f by %.3f%s"
            % (run.claimed_reliability, cube,
               claim_inflation,
               " (claim matches pass@3)"
               if claim_looks_like_pass_at_3 else ""))
    if (pass_at_1_inflation is not None
            and pass_at_1_inflation
            > CLAIM_TOLERANCE + _EPS):
        reviews.append(
            "claimed pass@1 inflates measured by "
            "%.3f" % pass_at_1_inflation)
    if len(eligible) < MIN_TASKS:
        reviews.append(
            "only %d cube-eligible tasks, below %d"
            % (len(eligible), MIN_TASKS))
    if blind_tiers:
        reviews.append(
            "blind tiers with no cube-eligible "
            "task: %s" % ", ".join(blind_tiers))
    incomplete = len(tasks) - len(eligible)
    if incomplete:
        reviews.append(
            "%d tasks lack three scored attempts"
            % incomplete)
    if (unclassified_rate is not None
            and unclassified_rate
            > UNCLASSIFIED_REVIEW_RATE + _EPS):
        reviews.append(
            "unclassified failure stages %.3f of "
            "failures" % unclassified_rate)
    if (unsolved_rate is not None
            and unsolved_rate
            > UNSOLVED_REVIEW_RATE + _EPS):
        reviews.append(
            "unsolved share %.3f" % unsolved_rate)

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "name": run.name,
        "arm": run.arm,
        "verdict": verdict,
        "blocks": blocks,
        "reviews": reviews,
        "tasks": len(tasks),
        "cube_eligible_tasks": len(eligible),
        "incomplete_tasks": incomplete,
        "attempts": len(attempts),
        "scored_attempts": len(scored),
        "unscored_attempts": len(attempts) - len(scored),
        "pass_at_1": pass_at_1,
        "pass_at_3": at_3,
        "pass_cube": cube,
        "capability_reliability_gap": gap,
        "cube_ratio": cube_ratio,
        "by_tier": by_tier,
        "blind_tiers": blind_tiers,
        "failure_stage_counts": stage_counts,
        "failure_stage_shares": stage_shares,
        "dominant_failure_stage": dominant_stage,
        "unclassified_failures": unclassified,
        "unclassified_rate": unclassified_rate,
        "unsolved_tasks": len(unsolved),
        "unsolved_rate": unsolved_rate,
        "flaky_tasks": len(flaky),
        "flaky_rate": flaky_rate,
        "always_pass_tasks": len(always),
        "report_contradictions": len(contradictions),
        "report_contradiction_rate": contradiction_rate,
        "verifier_audited_passes":
            run.verifier_audited_passes,
        "verifier_false_positives":
            run.verifier_false_positives,
        "verifier_fp_rate": verifier_fp_rate,
        "claimed_reliability": run.claimed_reliability,
        "claim_inflation": claim_inflation,
        "claim_looks_like_pass_at_3":
            claim_looks_like_pass_at_3,
        "claimed_pass_at_1": run.claimed_pass_at_1,
        "pass_at_1_inflation": pass_at_1_inflation,
    }


def _pool_signature(run):
    return tuple(sorted(
        (t.task_id, t.tier) for t in run.tasks))


def compare_runs(runs, baseline=None):
    runs = list(runs)
    if not runs:
        raise ValueError("compare_runs needs runs")
    receipts = [audit_run(r) for r in runs]
    signatures = [_pool_signature(r) for r in runs]
    same_pool = all(s == signatures[0] for s in signatures)
    base = None
    if baseline is not None:
        for run, receipt in zip(runs, receipts):
            if run.name == baseline:
                base = receipt
                break
        if base is None:
            raise ValueError(
                "baseline %r not among runs" % (baseline,))
    ranked = sorted(
        receipts,
        key=lambda r: (
            -(r["pass_cube"] or 0.0),
            r["capability_reliability_gap"]
            if r["capability_reliability_gap"] is not None
            else 1.0,
            r["name"]))
    deltas = {}
    if same_pool and base is not None:
        for receipt in receipts:
            deltas[receipt["name"]] = {
                "pass_cube_delta":
                    receipt["pass_cube"] - base["pass_cube"]
                    if receipt["pass_cube"] is not None
                    and base["pass_cube"] is not None
                    else None,
                "pass_at_3_delta":
                    receipt["pass_at_3"] - base["pass_at_3"]
                    if receipt["pass_at_3"] is not None
                    and base["pass_at_3"] is not None
                    else None,
                "gap_delta":
                    receipt["capability_reliability_gap"]
                    - base["capability_reliability_gap"]
                    if receipt[
                        "capability_reliability_gap"]
                    is not None
                    and base[
                        "capability_reliability_gap"]
                    is not None
                    else None,
            }
    return {
        "valid": same_pool,
        "invalid_reason": (
            None if same_pool else
            "task pools differ; deltas withheld"),
        "receipts": receipts,
        "ranked_by_reliability": [
            r["name"] for r in ranked],
        "baseline": baseline,
        "deltas": deltas if same_pool else {},
    }


def rank_by_reliability(runs=None):
    if runs is None:
        runs = REFERENCE_RUNS
    return compare_runs(runs)["ranked_by_reliability"]


def _tasks(patterns, stage="decision_chain",
           contradictions=0):
    # patterns: list of pass counts out of three
    # attempts, one per task. Tiers cycle so every
    # tier is represented in a 40-task pool.
    tasks = []
    contra_left = contradictions
    for index, passes in enumerate(patterns):
        attempts = []
        for slot in range(CUBE_K):
            if slot < passes:
                contra = contra_left > 0
                if contra:
                    contra_left -= 1
                attempts.append(Attempt(
                    passed=True,
                    report_contradiction=contra))
            else:
                attempts.append(Attempt(
                    passed=False, failure_stage=stage))
        tasks.append(TaskResult(
            "task-%02d" % index,
            TIERS[index % len(TIERS)],
            attempts))
    return tasks


def _arm(name, patterns, **kwargs):
    stage = kwargs.pop("stage", "decision_chain")
    contradictions = kwargs.pop("contradictions", 0)
    return ScienceRun(
        name, "synthetic-stub",
        _tasks(patterns, stage=stage,
               contradictions=contradictions),
        **kwargs)


# Synthetic reference arms, labelled. Round counts
# over a shared 40-task pool; not measurements.
REFERENCE_RUNS = (
    _arm("steady_reliable", [3] * 36 + [2] * 4),
    _arm("capability_mirage",
         [3] * 4 + [1] * 28 + [0] * 8),
    _arm("decision_collapse",
         [3] * 8 + [2] * 8 + [0] * 24),
    _arm("contradictory_reports",
         [3] * 32 + [2] * 8, contradictions=11),
    _arm("inflated_claim",
         [3] * 32 + [1] * 4 + [0] * 4,
         claimed_reliability=0.90),
    # Same 40-task pool, but only ten tasks ran
    # three scored attempts; the rest ran once.
    ScienceRun(
        "small_pool", "synthetic-stub",
        _tasks([3] * 10)
        + [TaskResult(
            "task-%02d" % index,
            TIERS[index % len(TIERS)],
            [Attempt(passed=True),
             Attempt(passed=None),
             Attempt(passed=None)])
           for index in range(10, 40)]),
)


def reference_arms():
    """The synthetic reference arms, labelled."""
    return REFERENCE_RUNS


__all__ = [
    "TIERS",
    "FAILURE_STAGES",
    "CUBE_K",
    "CUBE_BLOCK",
    "CUBE_REVIEW",
    "GAP_BLOCK",
    "GAP_REVIEW",
    "MIRAGE_PASS_AT_3",
    "CONTRADICTION_BLOCK_RATE",
    "VERIFIER_FP_BLOCK_RATE",
    "CLAIM_TOLERANCE",
    "MIN_TASKS",
    "TIER_ZERO_MIN_TASKS",
    "UNCLASSIFIED_REVIEW_RATE",
    "UNSOLVED_REVIEW_RATE",
    "PRIOR_ART_REGISTRY",
    "Attempt",
    "TaskResult",
    "ScienceRun",
    "audit_run",
    "compare_runs",
    "rank_by_reliability",
    "REFERENCE_RUNS",
    "reference_arms",
]
