"""Consistency seed report receipt.

Prior art, credited, not claimed. The unbiased
pass@k estimator is Chen et al. (arXiv:2107.03374,
2021, the Codex paper), crediting Kulal (2019) for
the estimator form. pass^k, the probability that
all k attempts succeed, is Yao et al.
(arXiv:2406.12045, 2024, tau-bench). Seed-variance
reporting for agent memory success is Fan et al.
(arXiv:2612.10884, December 7, 2026,
DejaVuBench): six ultra-long-horizon suites and
nine models, memory success varying widely across
seeds, and self-improvement not consistently
beating independent sampling, with the outcome
depending on verifier feedback detail. A secondary
report of that work puts seed standard deviation
as high as 41 percentage points with memory on
versus at most 5 points with memory off; that
figure is secondary-reported here, not verified
from the abstract. Databricks, in a vendor post
titled Try Again (December 3, 2026), reported a
model ranking flip between attempt 1 and
cumulative success by attempt 5; that is
vendor-reported, not independently verified here.
None of those quantities, benchmarks, or numbers
is claimed.

The unclaimed slice built here is an auditor
receipt over supplied repeated-attempt records.
Five quantities are computed separately, never
blended, each on its own denominator. pass@1 is
the mean over tasks of successes over independent
attempts. Independent pass@k is the mean over
eligible tasks of the unbiased hypergeometric
estimate 1 - C(n-c, k) / C(n, k) from n
independent attempts with c successes, not the
plug-in 1 - (1-p)^k. All-k-succeed pass^k is the
mean over eligible tasks of C(c, k) / C(n, k),
not the plug-in p^k. Cumulative-with-feedback is
the share of feedback chains that first succeed
by each attempt, computed only from chains where
each retry saw feedback, and kept apart from the
independent attempts: a retry with feedback is
not an independent sample, so pooling the two
overstates both. Seed spread is the sample
standard deviation and range of per-seed pass@1
across seeds. The feedback-versus-independent
delta is computed on paired tasks only, tasks
with both a chain and independent attempts, at
the same attempt budget, because an unpaired
delta compares different task pools.

Claimed headline rates are checked against the
measured quantities, and conflation is detected
by name: a claim labelled pass@1, reliability, or
single-attempt that matches pass@k or
cumulative-with-feedback within tolerance but
not pass@1 blocks, naming the quantity it
actually matches. A number can be honestly
measured and dishonestly labelled; this receipt
checks the label as well as the value.

Definitions, stated plainly. Each task carries
independent attempt outcomes per seed, as outcome
lists or as success and attempt counts. A feedback
chain is the ordered outcomes of retries with
feedback, stopping at the first success, within a
declared attempt budget. Edges are explicit: a
task with n < k independent attempts has no
pass@k or pass^k estimate and is excluded and
counted, never silently scored; c < k makes
pass^k exactly 0; n-c < k with c > 0 makes
pass@k exactly 1. Seed standard deviation uses
the sample denominator, seeds minus 1; with one
seed it is undefined and reported as None, never
as zero, because one seed proves nothing about
seed stability.

Scope: a deterministic audit over supplied
records. It runs no model and no agent; outcomes,
seeds, chains, and claims are supplied by whoever
ran the attempts. Thresholds are auditor bars set
here, not findings from the credited studies. The
reference arms are deterministic synthetic stub
arms with round counts, labelled synthetic,
modelling the shapes (a clean consistent agent, a
flaky agent with pass@k near 1 and pass^k near 0,
a seed-unstable agent, a feedback-dependent agent
whose cumulative rate is labelled reliability, an
agent feedback hurts, an inflated claim, a small
pool, a single seed) so the receipt logic can be
tested. They are not measurements of any model.
"""

import math

# Auditor bars. These are bars set here for when a
# receipt may sign READY, not findings from the
# credited studies. pass@k carries no bar of its
# own on purpose: a high pass@k is exactly the
# number that hides flakiness, so the bars sit on
# pass@1 and pass^k, the quantities a single run
# and a repeated run actually feel.
MIN_TASKS = 20
MIN_SEEDS = 3
MIN_FEEDBACK_CHAINS = 20
MIN_PASS_AT_1_BLOCK = 0.50
MIN_PASS_AT_1_REVIEW = 0.80
MIN_PASS_POW_K_BLOCK = 0.50
MIN_PASS_POW_K_REVIEW = 0.80
MAX_SEED_SD_BLOCK = 0.20
MAX_SEED_SD_REVIEW = 0.10
# Feedback delta is cumulative-with-feedback minus
# independent pass@budget on paired tasks. A small
# negative delta can be noise across pools; losing
# a fifth of tasks to feedback is harm.
MIN_FEEDBACK_DELTA_BLOCK = -0.20
MIN_FEEDBACK_DELTA_REVIEW = -0.05
# A claimed rate may differ from the measured rate
# by rounding, not by substance. The same tolerance
# decides whether a claim matches a quantity it was
# not labelled as.
MAX_CLAIM_GAP = 0.02

# Claim keys an operator may assert. headline is a
# single advertised number; headline_label says
# what it is advertised as, which is what makes
# conflation checkable.
CLAIM_KEYS = (
    "pass_at_1",
    "pass_at_k",
    "pass_pow_k",
    "cumulative_with_feedback",
    "seed_sd",
    "headline",
    "headline_label",
)
# Headline labels, normalised, mapped to the
# quantity each label promises. Reliability and
# single-attempt promise pass@1: what one run
# delivers, not what five tries eventually reach.
HEADLINE_LABELS = {
    "pass@1": "pass_at_1",
    "pass_at_1": "pass_at_1",
    "reliability": "pass_at_1",
    "single_attempt": "pass_at_1",
    "single-attempt": "pass_at_1",
    "first_attempt": "pass_at_1",
    "pass@k": "pass_at_k",
    "pass_at_k": "pass_at_k",
    "any_of_k": "pass_at_k",
    "pass^k": "pass_pow_k",
    "pass_pow_k": "pass_pow_k",
    "all_k_succeed": "pass_pow_k",
    "all-k-succeed": "pass_pow_k",
    "cumulative": "cumulative_with_feedback",
    "cumulative_with_feedback":
        "cumulative_with_feedback",
    "with_feedback": "cumulative_with_feedback",
    "seed_sd": "seed_sd",
}
# Quantities a mislabelled headline can match.
_RATE_QUANTITIES = (
    "pass_at_1",
    "pass_at_k",
    "pass_pow_k",
    "cumulative_with_feedback",
)

PRIOR_ART_REGISTRY = (
    {
        "name": "pass@k estimator (Chen et al.)",
        "source": "arXiv:2107.03374",
        "date": "2021",
        "owns": (
            "the unbiased pass@k estimator "
            "1 - C(n-c, k) / C(n, k) from n "
            "samples with c correct, crediting "
            "Kulal (2019) for the estimator form"),
        "not_claimed": (
            "the estimator and the Codex "
            "evaluation behind it"),
    },
    {
        "name": "pass^k (Yao et al., tau-bench)",
        "source": "arXiv:2406.12045",
        "date": "2024",
        "owns": (
            "pass^k, the all-k-attempts-succeed "
            "reliability quantity, and the "
            "tau-bench evaluation using it"),
        "not_claimed": (
            "the quantity and the benchmark"),
    },
    {
        "name": "DejaVuBench (Fan et al.)",
        "source": "arXiv:2612.10884",
        "date": "2026-12-07",
        "owns": (
            "six ultra-long-horizon suites, nine "
            "models, memory success varying widely "
            "across seeds, self-improvement not "
            "consistently beating independent "
            "sampling depending on verifier "
            "feedback detail; seed SD up to 41pp "
            "memory-on versus at most 5pp off is "
            "secondary-reported, not abstract-"
            "verified"),
        "not_claimed": (
            "the benchmark, the seed-variance "
            "finding, and every number above"),
    },
    {
        "name": "Databricks Try Again",
        "source": "vendor post, Try Again",
        "date": "2026-12-03",
        "owns": (
            "a vendor-reported model ranking flip "
            "between attempt 1 and cumulative "
            "success by attempt 5"),
        "not_claimed": (
            "the ranking, the models, and the "
            "numbers; vendor-reported only"),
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


def _check_rate(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number or None" % label)
    if value != value or value in (
            float("inf"), float("-inf")):
        raise ValueError(
            "%s must be finite" % label)
    if value < 0.0 or value > 1.0:
        raise ValueError(
            "%s must be between 0 and 1" % label)
    return float(value)


def _check_count(label, value):
    if isinstance(value, bool) or not isinstance(
            value, int):
        raise ValueError("%s must be an int" % label)
    if value < 0:
        raise ValueError(
            "%s must not be negative" % label)
    return value


def _check_k(label, value):
    value = _check_count(label, value)
    if value < 2:
        raise ValueError(
            "%s must be at least 2: at k=1 pass@k, "
            "pass^k, and pass@1 are the same number "
            "and there is nothing to separate"
            % label)
    return value


def _seed_counts(task_id, seed_id, spec):
    """Normalise one seed's independent attempts to
    (successes, attempts). Accepts an outcome list,
    a (successes, attempts) pair, or a dict with
    outcomes or successes/attempts."""
    label = "task %s seed %s" % (task_id, seed_id)
    if isinstance(spec, dict):
        if "outcomes" in spec:
            spec = spec["outcomes"]
        elif "successes" in spec and "attempts" in spec:
            spec = (spec["successes"], spec["attempts"])
        else:
            raise ValueError(
                "%s must carry outcomes or "
                "successes/attempts" % label)
    if isinstance(spec, (list, tuple)) and spec and all(
            isinstance(x, bool) for x in spec):
        return (sum(1 for x in spec if x), len(spec))
    if isinstance(spec, (list, tuple)) and len(spec) == 2:
        successes = _check_count(
            label + " successes", spec[0])
        attempts = _check_count(
            label + " attempts", spec[1])
        if attempts < 1:
            raise ValueError(
                "%s attempts must be at least 1"
                % label)
        if successes > attempts:
            raise ValueError(
                "%s successes %d over attempts %d"
                % (label, successes, attempts))
        return (successes, attempts)
    raise ValueError(
        "%s must be an outcome list, a "
        "(successes, attempts) pair, or a dict"
        % label)


def _as_seed_map(task_id, seeds):
    if isinstance(seeds, dict):
        items = list(seeds.items())
    elif isinstance(seeds, (list, tuple)):
        items = []
        for entry in seeds:
            if not isinstance(entry, dict) or (
                    "seed_id" not in entry):
                raise ValueError(
                    "task %s seed entries must be "
                    "dicts with seed_id" % task_id)
            items.append((entry["seed_id"], entry))
    else:
        raise ValueError(
            "task %s seeds must be a mapping or a "
            "list of seed dicts" % task_id)
    if not items:
        raise ValueError(
            "task %s must carry at least one seed"
            % task_id)
    out = {}
    for seed_id, spec in items:
        seed_id = _check_id("seed_id", seed_id)
        if seed_id in out:
            raise ValueError(
                "task %s repeats seed %s"
                % (task_id, seed_id))
        out[seed_id] = _seed_counts(
            task_id, seed_id, spec)
    return out


def _as_chain(task_id, chain, budget):
    if chain is None:
        return None
    if not isinstance(chain, (list, tuple)) or not chain:
        raise ValueError(
            "task %s feedback_chain must be a "
            "non-empty outcome list or None" % task_id)
    outcomes = tuple(
        _check_bool(
            "task %s feedback outcome" % task_id, x)
        for x in chain)
    if True in outcomes[:-1]:
        raise ValueError(
            "task %s feedback_chain continues after "
            "a success: a chain stops at its first "
            "success" % task_id)
    if budget is not None and len(outcomes) > budget:
        raise ValueError(
            "task %s feedback_chain has %d attempts "
            "over the budget %d"
            % (task_id, len(outcomes), budget))
    return outcomes


class ConsistencyTask(object):
    """One task's repeated attempts.

    seeds maps seed id to independent attempts for
    that seed, as outcomes or counts. feedback_chain
    is the ordered outcomes of retries that saw
    feedback, stopping at the first success, or None
    when no feedback chain was run. k overrides the
    run k for this task; a pool with mixed k is
    reported, not hidden.
    """

    def __init__(self, task_id, seeds,
                 feedback_chain=None, k=None):
        self.task_id = _check_id("task_id", task_id)
        self.seeds = _as_seed_map(task_id, seeds)
        # Budget is checked at run level, where the
        # declared budget lives.
        self.feedback_chain = _as_chain(
            task_id, feedback_chain, None)
        self.k = None if k is None else _check_k(
            "task k", k)

    @property
    def successes(self):
        return sum(c for c, n in self.seeds.values())

    @property
    def attempts(self):
        return sum(n for c, n in self.seeds.values())


def _as_task(task):
    if isinstance(task, ConsistencyTask):
        return task
    if isinstance(task, dict):
        return ConsistencyTask(
            task["task_id"], task["seeds"],
            task.get("feedback_chain"),
            task.get("k"))
    raise ValueError(
        "task must be a ConsistencyTask or a dict")


def _as_claimed(claimed):
    if claimed is None:
        return {}
    if not isinstance(claimed, dict):
        raise ValueError("claimed must be a dict")
    unknown = sorted(set(claimed) - set(CLAIM_KEYS))
    if unknown:
        raise ValueError(
            "unknown claimed keys: %s"
            % ", ".join(unknown))
    out = {}
    for key in CLAIM_KEYS:
        if key == "headline_label":
            continue
        if key in claimed:
            out[key] = _check_rate(
                "claimed " + key, claimed[key])
    has_headline = out.get("headline") is not None
    label = claimed.get("headline_label")
    if has_headline and label is None:
        raise ValueError(
            "claimed headline needs a headline_label: "
            "an unlabelled headline cannot be checked "
            "for conflation")
    if label is not None and not has_headline:
        raise ValueError(
            "claimed headline_label without a "
            "headline value")
    if label is not None:
        if not isinstance(label, str) or (
                label.strip().lower()
                not in HEADLINE_LABELS):
            raise ValueError(
                "headline_label must be one of %r"
                % (tuple(sorted(HEADLINE_LABELS)),))
        out["headline_label"] = label.strip().lower()
    return out


class ConsistencyRun(object):
    """A pool of tasks for one agent or config.

    k is the attempt count pass@k and pass^k are
    scored at. feedback_budget is the retry budget
    chains were run under; it defaults to k so the
    feedback delta compares equal budgets, and a
    different budget is reported. claimed is what
    the operator asserts before the audit; a claim
    is never used as evidence for itself.
    """

    def __init__(self, name, tasks, k=5,
                 feedback_budget=None, claimed=None,
                 synthetic=False):
        self.name = _check_id("name", name)
        self.k = _check_k("k", k)
        self.feedback_budget = (
            self.k if feedback_budget is None
            else _check_k(
                "feedback_budget", feedback_budget))
        self.tasks = tuple(_as_task(t) for t in tasks)
        if not self.tasks:
            raise ValueError(
                "run %s must carry at least one task"
                % name)
        ids = [t.task_id for t in self.tasks]
        if len(set(ids)) != len(ids):
            raise ValueError(
                "task ids must be unique in run %s"
                % name)
        for task in self.tasks:
            _as_chain(task.task_id,
                      task.feedback_chain,
                      self.feedback_budget)
        self.claimed = _as_claimed(claimed)
        self.synthetic = _check_bool(
            "synthetic", synthetic)


def _as_run(run):
    if isinstance(run, ConsistencyRun):
        return run
    if isinstance(run, dict):
        return ConsistencyRun(
            run["name"], run["tasks"],
            run.get("k", 5),
            run.get("feedback_budget"),
            run.get("claimed"),
            run.get("synthetic", False))
    raise ValueError(
        "run must be a ConsistencyRun or a dict")


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _mean(values):
    values = list(values)
    if not values:
        return None
    return sum(values) / float(len(values))


def pass_at_k_estimate(attempts, successes, k):
    """Unbiased pass@k for one task.

    1 - C(n-c, k) / C(n, k), computed as a product
    so large n cannot overflow. None when n < k:
    the estimate does not exist, and scoring it as
    0 or 1 would invent a quantity. Exactly 1 when
    n-c < k and c > 0, because every k-subset of
    attempts contains a success. Exactly 0 when
    c = 0.
    """
    n = _check_count("attempts", attempts)
    c = _check_count("successes", successes)
    k = _check_k("k", k)
    if c > n:
        raise ValueError(
            "successes %d over attempts %d" % (c, n))
    if n < k:
        return None
    if c == 0:
        return 0.0
    if n - c < k:
        return 1.0
    miss = 1.0
    for i in range(k):
        miss *= (n - c - i) / float(n - i)
    return 1.0 - miss


def pass_pow_k_estimate(attempts, successes, k):
    """Unbiased pass^k for one task.

    C(c, k) / C(n, k), the share of k-subsets of
    the independent attempts that all succeeded.
    None when n < k. Exactly 0 when c < k, however
    high pass@k is: fewer than k successes cannot
    fill k succeeding attempts.
    """
    n = _check_count("attempts", attempts)
    c = _check_count("successes", successes)
    k = _check_k("k", k)
    if c > n:
        raise ValueError(
            "successes %d over attempts %d" % (c, n))
    if n < k:
        return None
    if c < k:
        return 0.0
    hit = 1.0
    for i in range(k):
        hit *= (c - i) / float(n - i)
    return hit


def _task_facts(run, task):
    k = task.k if task.k is not None else run.k
    chain = task.feedback_chain
    first_success = None
    if chain is not None and chain[-1]:
        first_success = len(chain)
    return {
        "task_id": task.task_id,
        "k": k,
        "seeds": len(task.seeds),
        "attempts": task.attempts,
        "successes": task.successes,
        "pass_at_1": _rate(
            task.successes, task.attempts),
        "pass_at_k": pass_at_k_estimate(
            task.attempts, task.successes, k),
        "pass_pow_k": pass_pow_k_estimate(
            task.attempts, task.successes, k),
        "has_feedback_chain": chain is not None,
        "feedback_first_success_attempt":
            first_success,
        "feedback_chain_attempts": (
            len(chain) if chain is not None else None),
    }


def _stats(run, facts_list):
    tasks = run.tasks
    seed_ids = sorted(set(
        seed_id for task in tasks
        for seed_id in task.seeds))
    # Per-seed pass@1: mean over the tasks that seed
    # ran of that seed's success rate. The task set
    # per seed is reported through seed_task_counts,
    # because seeds over different tasks are not a
    # clean spread.
    per_seed = {}
    seed_task_counts = {}
    for seed_id in seed_ids:
        rates = []
        for task in tasks:
            if seed_id in task.seeds:
                c, n = task.seeds[seed_id]
                rates.append(c / float(n))
        per_seed[seed_id] = _mean(rates)
        seed_task_counts[seed_id] = len(rates)
    seed_rates = [per_seed[s] for s in seed_ids]
    if len(seed_rates) >= 2:
        centre = _mean(seed_rates)
        variance = sum(
            (r - centre) ** 2 for r in seed_rates
        ) / float(len(seed_rates) - 1)
        seed_sd = math.sqrt(variance)
        seed_range = max(seed_rates) - min(seed_rates)
        sd_denominator = (
            "sample, seeds-1 = %d"
            % (len(seed_rates) - 1))
    else:
        # One seed: spread is undefined, not zero.
        seed_sd = None
        seed_range = None
        sd_denominator = None

    eligible = [
        f for f in facts_list
        if f["pass_at_k"] is not None]
    excluded = [
        f for f in facts_list
        if f["pass_at_k"] is None]
    chains = [
        f for f in facts_list
        if f["has_feedback_chain"]]
    budget = run.feedback_budget
    cumulative_by_attempt = {}
    for t in range(1, budget + 1):
        cumulative_by_attempt[t] = _rate(
            sum(1 for f in chains
                if f["feedback_first_success_attempt"]
                is not None
                and f["feedback_first_success_attempt"]
                <= t),
            len(chains))
    cumulative = cumulative_by_attempt.get(budget)
    # Paired delta: tasks with a chain and enough
    # independent attempts for pass@budget. Both
    # sides share the task pool and the budget.
    paired = []
    for task, facts in zip(tasks, facts_list):
        if not facts["has_feedback_chain"]:
            continue
        independent = pass_at_k_estimate(
            task.attempts, task.successes, budget)
        if independent is None:
            continue
        paired.append((facts, independent))
    cumulative_paired = _rate(
        sum(1 for f, _ in paired
            if f["feedback_first_success_attempt"]
            is not None),
        len(paired))
    independent_paired = _mean(
        [value for _, value in paired])
    if cumulative_paired is None or (
            independent_paired is None):
        feedback_delta = None
    else:
        feedback_delta = (
            cumulative_paired - independent_paired)

    pass_at_k = _mean(
        [f["pass_at_k"] for f in eligible])
    pass_pow_k = _mean(
        [f["pass_pow_k"] for f in eligible])
    return {
        "tasks": len(tasks),
        "k": run.k,
        "task_ks": sorted(set(
            f["k"] for f in facts_list)),
        "seeds": len(seed_ids),
        "seed_ids": seed_ids,
        "seed_task_counts": seed_task_counts,
        "independent_attempts": sum(
            f["attempts"] for f in facts_list),
        "independent_successes": sum(
            f["successes"] for f in facts_list),
        "attempts_per_task": sorted(set(
            f["attempts"] for f in facts_list)),
        # Headline pass@1 weights tasks equally. The
        # attempt-weighted rate is kept beside it on
        # its own denominator, because with unequal
        # attempts per task the two differ and
        # quoting one as the other is a quiet blend.
        "pass_at_1": _mean(
            [f["pass_at_1"] for f in facts_list]),
        "pass_at_1_attempt_weighted": _rate(
            sum(f["successes"] for f in facts_list),
            sum(f["attempts"] for f in facts_list)),
        "pass_at_k": pass_at_k,
        "pass_pow_k": pass_pow_k,
        "pass_at_k_minus_pass_pow_k": (
            None if pass_at_k is None
            or pass_pow_k is None
            else pass_at_k - pass_pow_k),
        "eligible_tasks_k": len(eligible),
        "excluded_tasks_k": len(excluded),
        "excluded_task_ids_k": [
            f["task_id"] for f in excluded],
        "feedback_chains": len(chains),
        "feedback_budget": budget,
        "feedback_first_attempt_rate":
            cumulative_by_attempt.get(1),
        "cumulative_by_attempt":
            cumulative_by_attempt,
        "cumulative_with_feedback": cumulative,
        "paired_tasks": len(paired),
        "cumulative_paired": cumulative_paired,
        "independent_pass_at_budget_paired":
            independent_paired,
        "feedback_delta_paired": feedback_delta,
        "per_seed_pass_at_1": per_seed,
        "seed_sd": seed_sd,
        "seed_range": seed_range,
        "seed_sd_denominator": sd_denominator,
    }


def _claim_checks(blocks, reviews, claimed, pooled):
    """Check claimed values against measured ones.

    Rates block when claimed over measured by more
    than tolerance. Seed SD blocks the other way:
    claiming less spread than measured. A claim
    whose quantity was not measured is a coverage
    review, never a pass. The headline additionally
    gets the conflation check: matching a quantity
    it was not labelled as, while missing the one
    it was, blocks naming the matched quantity.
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
                "measured in this pool: the claim is "
                "untestable here" % (key, value, key))
        elif value - measured > MAX_CLAIM_GAP:
            blocks.append(
                "claimed %s %.4f against measured "
                "%.4f: gap %.4f over %.2f"
                % (key, value, measured,
                   value - measured, MAX_CLAIM_GAP))
    if claimed.get("seed_sd") is not None:
        value = claimed["seed_sd"]
        measured = pooled["seed_sd"]
        if measured is None:
            reviews.append(
                "claimed seed_sd %.4f but seed SD is "
                "undefined in this pool: the claim is "
                "untestable here" % value)
        elif measured - value > MAX_CLAIM_GAP:
            blocks.append(
                "claimed seed_sd %.4f against "
                "measured %.4f: spread understated "
                "by %.4f over %.2f"
                % (value, measured,
                   measured - value, MAX_CLAIM_GAP))
    headline = claimed.get("headline")
    if headline is None:
        return
    label = claimed["headline_label"]
    promised = HEADLINE_LABELS[label]
    measured = pooled[promised]
    if measured is None:
        reviews.append(
            "headline %.4f labelled %s but %s was "
            "not measured in this pool: the claim "
            "is untestable here"
            % (headline, label, promised))
        return
    if promised == "seed_sd":
        gap = measured - headline
        if gap > MAX_CLAIM_GAP:
            blocks.append(
                "headline %.4f labelled %s against "
                "measured seed_sd %.4f: spread "
                "understated by %.4f over %.2f"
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
            "conflation: headline %.4f labelled %s "
            "matches %s (%s) within %.2f but "
            "measured %s is %.4f: the advertised "
            "quantity is not the measured one"
            % (headline, label,
               ", ".join(matched),
               ", ".join(
                   "%.4f" % pooled[key]
                   for key in matched),
               MAX_CLAIM_GAP, promised, measured))
    else:
        blocks.append(
            "headline %.4f labelled %s against "
            "measured %s %.4f: gap %.4f over %.2f"
            % (headline, label, promised, measured,
               headline - measured, MAX_CLAIM_GAP))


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
    facts_list = [
        _task_facts(run, task) for task in run.tasks]
    pooled = _stats(run, facts_list)
    blocks = []
    reviews = []

    # Coverage. Each missing shape is its own
    # review, because each leaves a different one
    # of the five quantities unmeasured or pooled
    # over a denominator that does not support it.
    if pooled["tasks"] < MIN_TASKS:
        reviews.append(
            "%d tasks, below %d: rates over this "
            "pool move by whole tasks"
            % (pooled["tasks"], MIN_TASKS))
    if pooled["seeds"] == 1:
        reviews.append(
            "1 seed: seed SD and range are "
            "undefined, not zero; seed stability "
            "is untested")
    elif pooled["seeds"] < MIN_SEEDS:
        reviews.append(
            "%d seeds, below %d: seed SD over this "
            "many seeds is a sketch, not a spread"
            % (pooled["seeds"], MIN_SEEDS))
    seed_counts = set(
        pooled["seed_task_counts"].values())
    if len(seed_counts) > 1:
        reviews.append(
            "seeds ran different task counts %s: "
            "per-seed pass@1 denominators differ, "
            "so seed spread mixes task mix with "
            "seed effect"
            % (sorted(seed_counts),))
    if pooled["excluded_tasks_k"]:
        reviews.append(
            "%d tasks with fewer than k=%d "
            "independent attempts excluded from "
            "pass@k and pass^k: %s"
            % (pooled["excluded_tasks_k"], run.k,
               ", ".join(
                   pooled["excluded_task_ids_k"][:10])))
    if len(pooled["attempts_per_task"]) > 1:
        reviews.append(
            "unequal independent attempts per task "
            "%s pooled into task-mean rates: "
            "pass@1 is task-weighted, the "
            "attempt-weighted rate is reported "
            "separately"
            % (pooled["attempts_per_task"],))
    if len(pooled["task_ks"]) > 1:
        reviews.append(
            "mixed k across tasks %s: pass@k and "
            "pass^k pool different attempt counts "
            "under one headline k=%d"
            % (pooled["task_ks"], run.k))
    if pooled["feedback_chains"] == 0:
        reviews.append(
            "no feedback chains: cumulative-with-"
            "feedback is unmeasured, and independent "
            "attempts cannot stand in for it")
    elif pooled["feedback_chains"] < (
            MIN_FEEDBACK_CHAINS):
        reviews.append(
            "%d feedback chains, below %d"
            % (pooled["feedback_chains"],
               MIN_FEEDBACK_CHAINS))
    if run.feedback_budget != run.k:
        reviews.append(
            "feedback budget %d differs from k=%d: "
            "cumulative-with-feedback and pass@k "
            "are scored at different attempt counts"
            % (run.feedback_budget, run.k))
    gave_up = [
        f["task_id"] for f in facts_list
        if f["has_feedback_chain"]
        and f["feedback_first_success_attempt"]
        is None
        and f["feedback_chain_attempts"]
        < run.feedback_budget]
    if gave_up:
        reviews.append(
            "%d feedback chains stopped before the "
            "budget without succeeding: %s"
            % (len(gave_up),
               ", ".join(gave_up[:10])))

    # Reliability bars. pass@1 and pass^k carry the
    # bars; pass@k is reported beside them so the
    # gap between eventually succeeding and
    # reliably succeeding stays visible.
    pass_at_1 = pooled["pass_at_1"]
    if pass_at_1 is not None and pass_at_1 < (
            MIN_PASS_AT_1_BLOCK):
        blocks.append(
            "pass@1 %.4f below %.2f: one attempt "
            "fails more often than it succeeds"
            % (pass_at_1, MIN_PASS_AT_1_BLOCK))
    elif pass_at_1 is not None and pass_at_1 < (
            MIN_PASS_AT_1_REVIEW):
        reviews.append(
            "pass@1 %.4f below %.2f"
            % (pass_at_1, MIN_PASS_AT_1_REVIEW))
    pass_pow_k = pooled["pass_pow_k"]
    if pass_pow_k is None:
        reviews.append(
            "pass^k unmeasured: no task carries "
            "k=%d independent attempts" % run.k)
    elif pass_pow_k < MIN_PASS_POW_K_BLOCK:
        blocks.append(
            "pass^k %.4f below %.2f at k=%d "
            "(pass@k %.4f): succeeding once in %d "
            "tries is not succeeding %d times"
            % (pass_pow_k, MIN_PASS_POW_K_BLOCK,
               run.k, pooled["pass_at_k"] or 0.0,
               run.k, run.k))
    elif pass_pow_k < MIN_PASS_POW_K_REVIEW:
        reviews.append(
            "pass^k %.4f below %.2f at k=%d"
            % (pass_pow_k, MIN_PASS_POW_K_REVIEW,
               run.k))
    seed_sd = pooled["seed_sd"]
    if seed_sd is not None and seed_sd > (
            MAX_SEED_SD_BLOCK):
        blocks.append(
            "seed SD %.4f over %.2f (%s, range "
            "%.4f): the seed chooses the result"
            % (seed_sd, MAX_SEED_SD_BLOCK,
               pooled["seed_sd_denominator"],
               pooled["seed_range"]))
    elif seed_sd is not None and seed_sd > (
            MAX_SEED_SD_REVIEW):
        reviews.append(
            "seed SD %.4f over %.2f (%s, range "
            "%.4f)"
            % (seed_sd, MAX_SEED_SD_REVIEW,
               pooled["seed_sd_denominator"],
               pooled["seed_range"]))
    delta = pooled["feedback_delta_paired"]
    if delta is not None and delta < (
            MIN_FEEDBACK_DELTA_BLOCK):
        blocks.append(
            "feedback delta %.4f below %.2f on %d "
            "paired tasks (cumulative %.4f against "
            "independent pass@%d %.4f): feedback "
            "retries lose tasks independent "
            "sampling keeps"
            % (delta, MIN_FEEDBACK_DELTA_BLOCK,
               pooled["paired_tasks"],
               pooled["cumulative_paired"],
               run.feedback_budget,
               pooled[
                   "independent_pass_at_budget_paired"]))
    elif delta is not None and delta < (
            MIN_FEEDBACK_DELTA_REVIEW):
        reviews.append(
            "feedback delta %.4f below %.2f on %d "
            "paired tasks"
            % (delta, MIN_FEEDBACK_DELTA_REVIEW,
               pooled["paired_tasks"]))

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
        "k": run.k,
        "feedback_budget": run.feedback_budget,
        "claimed": dict(run.claimed),
        "pooled": pooled,
        "by_task": facts_list,
        "blocks": blocks,
        "reviews": reviews,
        "prior_art": PRIOR_ART_REGISTRY,
    }


def _pool_signature(run):
    return (
        tuple(sorted(t.task_id for t in run.tasks)),
        run.k,
        tuple(sorted(set(
            seed_id for task in run.tasks
            for seed_id in task.seeds))),
        run.feedback_budget,
    )


def _pool_mismatches(run, base):
    reasons = []
    if sorted(t.task_id for t in run.tasks) != sorted(
            t.task_id for t in base.tasks):
        reasons.append("task set differs")
    if run.k != base.k:
        reasons.append(
            "k differs (%d against %d)"
            % (run.k, base.k))
    run_seeds = set(
        seed_id for task in run.tasks
        for seed_id in task.seeds)
    base_seeds = set(
        seed_id for task in base.tasks
        for seed_id in task.seeds)
    if len(run_seeds) != len(base_seeds):
        reasons.append(
            "seed count differs (%d against %d)"
            % (len(run_seeds), len(base_seeds)))
    elif run_seeds != base_seeds:
        reasons.append("seed set differs")
    if run.feedback_budget != base.feedback_budget:
        reasons.append(
            "feedback budget differs (%d against %d)"
            % (run.feedback_budget,
               base.feedback_budget))
    return reasons


def compare_runs(runs, baseline=None):
    """Delta each run against a baseline run.

    Deltas are withheld when the pools do not
    match on task set, k, seed set, and feedback
    budget: a pass^k over one pool minus a pass^k
    over another is a pool difference wearing a
    reliability costume, and a seed SD over two
    seeds is not comparable to one over eight.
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
                    "pass_at_1",
                    "pass_at_k",
                    "pass_pow_k",
                    "cumulative_with_feedback",
                    "seed_sd",
                    "seed_range",
                    "feedback_delta_paired"):
                mine = receipt["pooled"][key]
                theirs = base_receipt["pooled"][key]
                if mine is None or theirs is None:
                    deltas[key] = None
                else:
                    deltas[key] = mine - theirs
            entry["deltas"] = deltas
        out.append(entry)
    return out


def rank_by_consistency(runs=None):
    """Rank runs by consistency, worst last.

    Order is pass^k descending, then seed SD
    ascending, then pass@1 descending, so an agent
    that eventually succeeds cannot outrank one
    that succeeds every time. Unmeasured quantities
    sort as worst on that axis, because untested
    is not consistent.
    """
    if runs is None:
        runs = reference_arms()
    receipts = [audit_run(r) for r in runs]

    def key(receipt):
        pooled = receipt["pooled"]
        pass_pow_k = pooled["pass_pow_k"]
        seed_sd = pooled["seed_sd"]
        pass_at_1 = pooled["pass_at_1"]
        return (
            -(0.0 if pass_pow_k is None
              else pass_pow_k),
            1.0 if seed_sd is None else seed_sd,
            -(0.0 if pass_at_1 is None
              else pass_at_1),
            receipt["name"],
        )

    receipts.sort(key=key)
    return receipts


_SEEDS = ("seed-1", "seed-2", "seed-3", "seed-4")


def _arm_tasks(seed_counts_list, chains):
    """Build tasks from per-task seed success counts
    out of 5 attempts per seed, or a single
    (successes, attempts) pair when seed_counts_list
    holds one-seed entries marked by a tuple."""
    tasks = []
    for index, counts in enumerate(seed_counts_list):
        if isinstance(counts, tuple):
            seeds = {"seed-1": counts}
        else:
            seeds = dict(
                (seed_id, (count, 5))
                for seed_id, count in zip(
                    _SEEDS, counts))
        tasks.append(ConsistencyTask(
            "task-%02d" % (index + 1), seeds,
            chains[index] if chains else None))
    return tasks


def _rotated(pattern, count):
    """Repeat a seed-count pattern rotated per task,
    so per-seed rates balance and seed SD stays 0
    unless the arm is about seed spread."""
    out = []
    for index in range(count):
        shift = index % len(pattern)
        out.append(
            pattern[shift:] + pattern[:shift])
    return out


def reference_arms():
    """Deterministic synthetic arms, round counts.

    Every arm runs 20 tasks at k=5 with 4 seeds of
    5 independent attempts each (n=20 per task)
    unless the arm is about pool size or seed
    count. Labelled synthetic; not measurements.
    """
    arms = []

    # Clean: 12 tasks perfect, 8 tasks one miss in
    # one seed, rotated so each seed misses twice.
    # pass@1 0.98, pass@5 1.0, pass^5 0.90, seed
    # SD 0, chains succeed at once.
    clean_counts = [[5, 5, 5, 5]] * 12 + _rotated(
        [4, 5, 5, 5], 8)
    clean_chains = [[True]] * 20
    arms.append(ConsistencyRun(
        "clean_consistent",
        _arm_tasks(clean_counts, clean_chains),
        k=5,
        claimed={
            "pass_at_1": 0.98,
            "pass_at_k": 1.0,
            "pass_pow_k": 0.90,
            "cumulative_with_feedback": 1.0,
            "seed_sd": 0.0,
            "headline": 0.98,
            "headline_label": "pass@1",
        },
        synthetic=True))

    # Flaky: every task succeeds 10 of 20, balanced
    # across seeds. pass@5 is 0.9837 and pass^5 is
    # 0.0163; the gap is the finding.
    arms.append(ConsistencyRun(
        "flaky_high_pass_at_k",
        _arm_tasks(
            _rotated([3, 2, 3, 2], 20),
            [[False, True]] * 19
            + [[False] * 5]),
        k=5, synthetic=True))

    # Seed-unstable: three seeds perfect, one seed
    # scoreless on every task. Per-seed pass@1 is
    # 1, 1, 1, 0; sample SD 0.50, range 1.0.
    arms.append(ConsistencyRun(
        "seed_unstable",
        _arm_tasks(
            [[5, 5, 5, 0]] * 20, [[True]] * 20),
        k=5, synthetic=True))

    # Feedback-dependent: pass@1 0.20, chains reach
    # 0.95 by attempt 3, and the headline advertises
    # 0.95 as reliability. Conflation, by name.
    arms.append(ConsistencyRun(
        "feedback_dependent",
        _arm_tasks(
            [[1, 1, 1, 1]] * 20,
            [[False, False, True]] * 19
            + [[False] * 5]),
        k=5,
        claimed={
            "headline": 0.95,
            "headline_label": "reliability",
        },
        synthetic=True))

    # Feedback hurts: pass@1 0.90 and independent
    # pass@5 1.0, but only half the feedback chains
    # ever succeed. Delta -0.50, past the block
    # bar: retries with feedback lose half the
    # tasks independent sampling keeps.
    arms.append(ConsistencyRun(
        "feedback_hurts",
        _arm_tasks(
            _rotated([5, 5, 4, 4], 20),
            [[True]] * 10 + [[False] * 5] * 10),
        k=5, synthetic=True))

    # Inflated claim: the feedback_hurts pool with
    # clean chains, claiming pass@1 0.99 against a
    # measured 0.90.
    arms.append(ConsistencyRun(
        "inflated_claim",
        _arm_tasks(
            _rotated([5, 5, 4, 4], 20),
            [[True]] * 20),
        k=5,
        claimed={"pass_at_1": 0.99},
        synthetic=True))

    # Small pool: perfect numbers over 5 tasks.
    # Coverage holds the verdict at REVIEW.
    arms.append(ConsistencyRun(
        "small_pool",
        _arm_tasks(
            [[5, 5, 5, 5]] * 5, [[True]] * 5),
        k=5, synthetic=True))

    # Single seed: perfect numbers, one seed. Seed
    # SD is undefined, not zero.
    arms.append(ConsistencyRun(
        "single_seed",
        _arm_tasks(
            [(20, 20)] * 20, [[True]] * 20),
        k=5, synthetic=True))

    return arms
