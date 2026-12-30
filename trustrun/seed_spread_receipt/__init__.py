"""Seed spread receipt.

Prior art, credited, not claimed. Fan et al.
(arXiv:2612.10884, December 7, 2026,
DejaVuBench) report agent memory
path-dependence: success varies widely
across seeds, external memory cuts
exploration cost without reliably raising
success, and any self-improvement benefit
depends on verifier feedback detail and
frequency. A secondary report of that work
puts seed standard deviation as high as 41
percentage points with memory on versus at
most 5 points with memory off; that figure
is secondary-reported here, not verified
from the paper, and no number from it
enters the receipt arithmetic. Repeated-run
agent evaluation statistics are also already
built elsewhere: fragompul/agentaudit
(GitHub, created 2026-10-22) already does
confidence intervals, variance
decomposition, ranking uncertainty, and
power planning for repeated-run agent eval;
agentrel (PyPI) already does variance
components, ICC, bootstrap confidence
intervals, pass@k, and pass^k; safety-stats
already does binomial bounds and
declared-limit PASS / FAIL / INCONCLUSIVE
verdicts. None of those quantities, tools,
or findings is claimed here. Trustrun's own
consistency_seed_report already computes
per-seed pass@1 standard deviation and
range, pass@k, pass^k, the
feedback-versus-independent delta, and
headline label conflation over per-task
attempt records; this module does not
re-headline those quantities.

The unclaimed slice built here is the
buyer-side arm-comparison receipt over
supplied (arm, seed) run rows. A buyer
declares a go / no-go bar before signing:
minimum mean success, minimum worst-seed
success, maximum seed standard deviation,
and optionally maximum cost per success.
The receipt recomputes, from the rows
alone, every arm's per-seed success rates,
mean, sample standard deviation, range,
worst and best seed, and median; each
memory arm against a memory-off control arm
(mean delta, worst-seed delta, standard
deviation ratio, exploration and cost
deltas); feedback-detail pricing between
arms differing only in feedback detail
(success gain per extra cost unit and per
1k extra tokens, cost per success, and the
cheapest arm meeting the buyer bar);
ranking inversion between arms ranked by
mean and the same arms ranked by worst
seed, pairwise and as a Kendall tau with
ties handled explicitly; and an
extra-seeds estimate for a declared
standard-error target, which is plain
arithmetic of the kind the credited power
planning tools already do, presented as
arithmetic and not as novelty.

Headline checks block by name: a best-seed
rate presented as arm success, a
single-seed headline when more seeds exist
or when only one seed was run, a mean
headline signed while the worst seed sits
below the buyer floor, a memory-arm
headline with no memory-off control arm
supplied, a claimed rate matching the
best-seed, worst-seed, or median rate
under a mean label, and a headline computed
over a selected seed subset rather than all
seeds run. Every rate is recomputed from
rows on a named denominator. Mean of
per-seed rates, pooled successes over
pooled attempts, best-seed rate, worst-seed
rate, and median per-seed rate are five
different numbers answering five different
questions. Undefined quantities are None,
never zero and never guessed: the standard
deviation of one seed is None, a standard
deviation ratio over a zero or undefined
control standard deviation is None, and a
gain per extra cost unit with missing cost
or non-positive extra cost is None.

Definitions, stated plainly. Each row is
one seed's run of one arm over a task
stream: arm name, memory mode (for example
none, in_context, file_store, external),
feedback detail (none, binary, detailed),
seed id, tasks attempted, tasks succeeded,
and optionally tokens, cost, exploration
steps, and a claimed headline rate with its
label for the arm. All rows of one arm must
agree on memory mode, feedback detail, and
any claimed headline; an arm is one
configuration run over several seeds, not a
pool of configurations. A memory-off
control arm is an arm whose memory mode is
none; the matched control for a memory arm
is a control with the same feedback detail
when one is supplied. Feedback pricing
pairs arms with the same memory mode and
different feedback detail, ordered none,
then binary, then detailed. Cost and token
deltas between arms are per-seed means, so
arms run over different seed counts still
compare on one seed's spend; cost per
success is total cost over total successes.

Scope: a deterministic auditor over
supplied rows. It runs no model, no agent,
and no memory system; rows, claims, and the
buyer bar are supplied by whoever ran the
arms. It judges the arithmetic, the
denominators, the control, the pricing, and
the headline, not whether memory is good:
an honest wide spread with every seed above
the buyer floor can still sign READY when
the declared bar allows it, and a high mean
over a collapsed worst seed cannot. The
buyer bar is the buyer's; the seed-count
bars are auditor bars set here. Neither is
a finding from the credited work. The
reference arms are deterministic synthetic
stub arms with round counts, labelled
synthetic. They are not measurements of any
model, memory system, or product.
"""

import math
from dataclasses import dataclass, field

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited work. Rates are fractions
# between 0 and 1 unless named pct.
# A claimed rate may differ from the measured
# one by rounding, not substance: half a
# percentage point.
MAX_CLAIM_GAP = 0.005
# Fewer seeds than this cannot sign READY for
# a go decision: two seeds give a standard
# deviation from a single gap, and one seed
# gives none at all.
MIN_SEEDS_FOR_READY = 3
# One seed blocks a go decision outright.
MIN_SEEDS_FOR_GO = 2
# An arm needs at least this many seeds before
# its mean and worst-seed ranks enter a
# ranking-inversion pair; a one-seed arm is
# named unrankable, not ranked.
MIN_SEEDS_FOR_RANKING = 2
# A seed run over fewer tasks than this has a
# coarse rate: at 9 tasks one task is eleven
# points, so the seed spread is mostly grain.
MIN_TASKS_PER_SEED = 10
# Seed denominators differing by at least this
# ratio make the mean of per-seed rates and
# the pooled rate answer visibly different
# questions.
MAX_SEED_DENOMINATOR_RATIO = 2.0
# Default declared standard-error target for
# the extra-seeds estimate: two points on the
# mean success rate.
DEFAULT_SE_TARGET = 0.02
# Values closer than this are tied for ranking
# and claim-matching purposes beyond the claim
# gap above.
TIE_EPSILON = 1e-12
# Bar comparisons allow float dust: the mean
# of three 0.70 seed rates is 0.6999... in
# binary and must not fail a 0.70 bar.
BAR_EPSILON = 1e-9

# Memory mode that makes an arm a control.
CONTROL_MEMORY_MODE = "none"
# Feedback detail ordering for pricing pairs.
# Unknown details sort after the known ones,
# alphabetically, and are named as supplied.
FEEDBACK_DETAIL_RANK = {"none": 0, "binary": 1, "detailed": 2,}

# Claimed headline labels the receipt can
# check, normalised, mapped to the quantity
# each label promises. Generic success labels
# promise the mean per-seed rate: what a
# typical seed delivers, not what the best
# seed reached. An honest best-seed or
# worst-seed label is checked against that
# quantity and does not block for being what
# it says.
CLAIM_LABELS = {"mean": "mean_rate", "mean_success": "mean_rate",
    "arm_success": "mean_rate", "success_rate": "mean_rate",
    "success": "mean_rate", "headline": "mean_rate",
    "typical_seed": "mean_rate", "best_seed": "best_seed_rate",
    "worst_seed": "worst_seed_rate", "median": "median_rate",
    "median_seed": "median_rate", "pooled": "pooled_rate",
    "single_seed": "single_seed_rate",}
# Quantities a mislabelled headline can match.
_MATCHABLE_QUANTITIES = ("mean_rate", "best_seed_rate", "worst_seed_rate",
    "median_rate", "pooled_rate",)

# Denominators, stated once so every rate in
# the receipt can be re-checked by hand.
RATE_DENOMINATORS = {"per_seed_rate": "tasks succeeded / tasks attempted "
        "within one (arm, seed) row", "mean_rate":
        "mean of per-seed rates over all " "seeds run for the arm",
    "pooled_rate": "total tasks succeeded / total tasks "
        "attempted over all seeds of the arm", "worst_seed_rate":
        "lowest per-seed rate over all seeds " "run for the arm",
    "best_seed_rate": "highest per-seed rate over all seeds "
        "run for the arm", "median_rate":
        "median per-seed rate over all seeds " "run for the arm", "seed_sd":
        "sample standard deviation (n-1) of "
        "per-seed rates; None for one seed", "cost_per_success":
        "total supplied cost / total tasks "
        "succeeded over all seeds of the arm", "tokens_per_success":
        "total supplied tokens / total tasks "
        "succeeded over all seeds of the arm", "se_of_mean":
        "seed_sd / sqrt(seed count); None " "when seed_sd is None",}

PRIOR_ART_REGISTRY = ({"name": "DejaVuBench (Fan et al.)",
        "source": "arXiv:2612.10884", "date": "2026-12-07", "owns": (
            "agent memory path-dependence: " "success varying widely across "
            "seeds, external memory cutting "
            "exploration cost without reliably "
            "raising success, self-improvement "
            "benefit depending on verifier "
            "feedback detail and frequency; seed "
            "SD up to 41pp memory-on versus at "
            "most 5pp off is secondary-reported, "
            "not verified from the paper"), "not_claimed": (
            "the benchmark, the path-dependence "
            "finding, and every number above"),}, {
        "name": "fragompul/agentaudit", "source": "GitHub",
        "date": "2026-10-22", "owns": ("confidence intervals, variance "
            "decomposition, ranking uncertainty, "
            "and power planning for repeated-run " "agent evaluation"),
        "not_claimed": ("the statistics, the power planning, "
            "and the tool"),}, {"name": "agentrel", "source": "PyPI",
        "date": "checked 2026-12-29", "owns": (
            "variance components, ICC, bootstrap "
            "confidence intervals, pass@k, and "
            "pass^k for agent reliability"), "not_claimed": (
            "the variance machinery and the " "package"),}, {
        "name": "safety-stats", "source": "checked 2026-12-29", "owns": (
            "binomial bounds and declared-limit "
            "PASS / FAIL / INCONCLUSIVE verdicts"), "not_claimed": (
            "the bounds, the declared-limit " "verdict form, and the tool"),},
    {"name": "consistency_seed_report " "(Trustrun)",
        "source": "this repository", "date": "checked 2026-12-29", "owns": (
            "per-seed pass@1 standard deviation "
            "and range, pass@k, pass^k, the "
            "feedback-versus-independent delta, "
            "and headline label conflation over " "per-task attempt records"),
        "not_claimed": ("those quantities; this receipt is "
            "the buyer-side arm comparison " "against a declared bar, not a "
            "second pass@k report"),},)


def _check_id(label, value):
    if not isinstance(value, str) or not value:
        raise ValueError("%s must be a non-empty string" % label)
    return value


def _check_optional_id(label, value):
    if value is None:
        return None
    return _check_id(label, value)


def _check_number(label, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a number" % label)
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError("%s must be finite" % label)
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
        raise ValueError("%s must be between 0 and 1" % label)
    return value


def _check_count(label, value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("%s must be an int" % label)
    if value < 0:
        raise ValueError("%s must not be negative" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _normalise_key(value):
    return value.strip().lower().replace("-", "_").replace(" ", "_")


@dataclass
class SeedRow(object):
    """One seed's run of one arm.

    claimed_rate and claimed_label describe
    the arm's headline as presented to the
    buyer; every row of the arm must carry
    the same claim or none. headline_seed_ids
    names the seeds the headline was computed
    over when that is declared; None means
    undeclared, not all seeds.
    """

    arm: str
    memory_mode: str
    feedback_detail: str
    seed_id: str
    tasks_attempted: int
    tasks_succeeded: int
    tokens: object = None
    cost: object = None
    exploration_steps: object = None
    claimed_rate: object = None
    claimed_label: object = None
    headline_seed_ids: object = None

    def __post_init__(self):
        label = "arm %r seed %r" % (self.arm, self.seed_id)
        self.arm = _check_id("arm", self.arm)
        self.memory_mode = _normalise_key(_check_id("memory_mode",
                      self.memory_mode))
        self.feedback_detail = _normalise_key(_check_id("feedback_detail",
                      self.feedback_detail))
        self.seed_id = _check_id("seed_id", self.seed_id)
        self.tasks_attempted = _check_count(label + " tasks_attempted",
            self.tasks_attempted)
        if self.tasks_attempted < 1:
            raise ValueError("%s tasks_attempted must be at "
                "least 1" % label)
        self.tasks_succeeded = _check_count(label + " tasks_succeeded",
            self.tasks_succeeded)
        if self.tasks_succeeded > self.tasks_attempted:
            raise ValueError("%s tasks_succeeded %d over "
                "tasks_attempted %d" % (label, self.tasks_succeeded,
                   self.tasks_attempted))
        for name in ("tokens", "cost", "exploration_steps"):
            value = _check_optional_number(label + " " + name,
                getattr(self, name))
            if value is not None and value < 0.0:
                raise ValueError("%s %s must not be negative" % (label, name))
            setattr(self, name, value)
        self.claimed_rate = _check_rate(label + " claimed_rate",
            self.claimed_rate)
        if self.claimed_label is not None:
            self.claimed_label = _normalise_key(_check_id("claimed_label",
                          self.claimed_label))
        if self.headline_seed_ids is not None:
            if isinstance(self.headline_seed_ids, str) or not isinstance(
                    self.headline_seed_ids, (list, tuple)):
                raise ValueError("%s headline_seed_ids must be "
                    "a list of seed ids or None" % label)
            self.headline_seed_ids = tuple(_check_id("headline seed id", seed)
                for seed in self.headline_seed_ids)

    @property
    def rate(self):
        return (self.tasks_succeeded / float(self.tasks_attempted))

    @property
    def is_memory_arm(self):
        return self.memory_mode != CONTROL_MEMORY_MODE


def _as_row(row):
    if isinstance(row, SeedRow):
        return row
    if isinstance(row, dict):
        return SeedRow(**row)
    raise ValueError("rows must be SeedRow objects or dicts")


@dataclass
class BuyerBar(object):
    """The buyer's declared go / no-go bar.

    Rates are fractions. max_cost_per_success
    is in whatever currency unit the rows'
    cost uses; None means the buyer declared
    no cost bar, not a bar of zero.
    """

    min_mean_success: float = 0.70
    min_worst_seed_success: float = 0.60
    max_seed_sd: float = 0.15
    max_cost_per_success: object = None

    def __post_init__(self):
        self.min_mean_success = _check_rate("min_mean_success",
            self.min_mean_success)
        self.min_worst_seed_success = _check_rate("min_worst_seed_success",
            self.min_worst_seed_success)
        self.max_seed_sd = _check_rate("max_seed_sd", self.max_seed_sd)
        self.max_cost_per_success = _check_optional_number(
                "max_cost_per_success", self.max_cost_per_success)
        if self.max_cost_per_success is not None \
                and self.max_cost_per_success < 0.0:
            raise ValueError("max_cost_per_success must not " "be negative")

    def to_dict(self):
        return {"min_mean_success": self.min_mean_success,
            "min_worst_seed_success": self.min_worst_seed_success,
            "max_seed_sd": self.max_seed_sd, "max_cost_per_success":
                self.max_cost_per_success,}


def _as_buyer_bar(bar):
    if bar is None:
        return BuyerBar()
    if isinstance(bar, BuyerBar):
        return bar
    if isinstance(bar, dict):
        return BuyerBar(**bar)
    raise ValueError("buyer_bar must be a BuyerBar, a dict, " "or None")


@dataclass
class SeedSpreadRun(object):
    """One supplied comparison: rows plus bar.

    se_target is the declared standard-error
    target for the extra-seeds estimate.
    """

    name: str
    rows: list
    buyer_bar: object = None
    se_target: float = DEFAULT_SE_TARGET
    synthetic: bool = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        if not isinstance(self.rows, (list, tuple)):
            raise ValueError("rows must be a list")
        self.rows = [_as_row(row) for row in self.rows]
        self.buyer_bar = _as_buyer_bar(self.buyer_bar)
        self.se_target = _check_number("se_target", self.se_target)
        if self.se_target <= 0.0:
            raise ValueError("se_target must be positive")
        self.synthetic = _check_bool("synthetic", self.synthetic)
        seen = set()
        arm_config = {}
        arm_claim = {}
        for row in self.rows:
            key = (row.arm, row.seed_id)
            if key in seen:
                raise ValueError("arm %r repeats seed %r"
                    % (row.arm, row.seed_id))
            seen.add(key)
            config = (row.memory_mode, row.feedback_detail)
            if row.arm in arm_config and arm_config[row.arm] != config:
                raise ValueError("arm %r mixes configurations "
                    "%r and %r; an arm is one " "configuration over seeds"
                    % (row.arm, arm_config[row.arm], config))
            arm_config[row.arm] = config
            claim = (row.claimed_rate, row.claimed_label,
                     row.headline_seed_ids)
            if row.arm in arm_claim and arm_claim[row.arm] != claim:
                raise ValueError("arm %r rows disagree on the "
                    "claimed headline %r versus %r"
                    % (row.arm, arm_claim[row.arm], claim))
            arm_claim[row.arm] = claim


def _as_run(run, buyer_bar=None, name=None):
    if isinstance(run, SeedSpreadRun):
        if buyer_bar is not None:
            run = SeedSpreadRun(name=run.name, rows=run.rows,
                buyer_bar=buyer_bar, se_target=run.se_target,
                synthetic=run.synthetic)
        return run
    if isinstance(run, (list, tuple)):
        return SeedSpreadRun(name=name or "supplied_rows",
            rows=list(run), buyer_bar=buyer_bar)
    if isinstance(run, dict):
        return SeedSpreadRun(**run)
    raise ValueError("run must be a SeedSpreadRun, a list of "
        "rows, or a dict")


def _ratio(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _mean(values):
    if not values:
        return None
    return sum(values) / float(len(values))


def _median(values):
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def _sample_sd(values):
    """Sample SD, n-1. None below two values."""
    if len(values) < 2:
        return None
    if all(value == values[0] for value in values):
        # Identical rates have SD exactly zero;
        # the float mean of repeated 0.70 values
        # is 0.6999... and would leave dust.
        return 0.0
    mean = _mean(values)
    variance = sum((value - mean) ** 2 for value in values
   ) / float(len(values) - 1)
    return math.sqrt(variance)


def seeds_needed_for_se(sd, current_seeds, se_target=DEFAULT_SE_TARGET):
    """Seeds needed for SE of the mean.

    Plain arithmetic of the kind the credited
    power-planning tools already do: the mean
    of n seeds with per-seed standard
    deviation sd has standard error
    sd / sqrt(n), so n must reach
    (sd / se_target) ** 2. Returns a dict with
    the total needed and the extra beyond
    current_seeds. Undefined sd gives None
    for both, never a guessed count. A zero
    sd needs one seed by the formula and no
    extra seeds, stated as arithmetic on the
    observed spread, not proof the next seed
    lands on the mean.
    """
    se_target = _check_number("se_target", se_target)
    if se_target <= 0.0:
        raise ValueError("se_target must be positive")
    current_seeds = _check_count("current_seeds", current_seeds)
    if sd is None:
        return {"seeds_needed_total": None, "extra_seeds_needed": None,
            "se_target": se_target, "basis": "seed_sd undefined (fewer "
                     "than two seeds); no count " "can be derived",}
    sd = _check_number("sd", sd)
    if sd < 0.0:
        raise ValueError("sd must not be negative")
    if sd == 0.0:
        needed = 1
    else:
        needed = int(math.ceil((sd / se_target) ** 2))
        needed = max(needed, 1)
    return {"seeds_needed_total": needed, "extra_seeds_needed": max(
            0, needed - current_seeds), "se_target": se_target,
        "basis": "ceil((seed_sd / se_target) ** 2) " "on the observed seed_sd",
   }


def _arm_rows(run):
    arms = {}
    for row in run.rows:
        arms.setdefault(row.arm, []).append(row)
    for rows in arms.values():
        rows.sort(key=lambda row: row.seed_id)
    return arms


def _optional_total(rows, name):
    """Total of an optional field over rows.

    None when any row lacks the field: a
    partial total over supplied rows only
    would price the arm on a selected subset
    of its seeds.
    """
    values = [getattr(row, name) for row in rows]
    if any(value is None for value in values):
        return None
    return sum(values)


def _arm_stats(run, arm, rows):
    rates = [row.rate for row in rows]
    per_seed = {}
    for row in rows:
        per_seed[row.seed_id] = {"rate": row.rate,
            "tasks_attempted": row.tasks_attempted,
            "tasks_succeeded": row.tasks_succeeded, "tokens": row.tokens,
            "cost": row.cost, "exploration_steps": row.exploration_steps,}
    worst_row = min(rows, key=lambda row: (row.rate, row.seed_id))
    best_row = max(rows, key=lambda row: (row.rate, row.seed_id))
    total_attempted = sum(row.tasks_attempted for row in rows)
    total_succeeded = sum(row.tasks_succeeded for row in rows)
    total_cost = _optional_total(rows, "cost")
    total_tokens = _optional_total(rows, "tokens")
    total_steps = _optional_total(rows, "exploration_steps")
    sd = _sample_sd(rates)
    seed_count = len(rows)
    se = None
    if sd is not None:
        se = sd / math.sqrt(seed_count)
    extra = seeds_needed_for_se(sd, seed_count, run.se_target)
    first = rows[0]
    denominators = [row.tasks_attempted for row in rows]
    return {"arm": arm, "memory_mode": first.memory_mode,
        "feedback_detail": first.feedback_detail,
        "is_memory_arm": first.is_memory_arm, "seed_count": seed_count,
        "seed_ids": [row.seed_id for row in rows], "per_seed": per_seed,
        "per_seed_rates": {row.seed_id: row.rate for row in rows},
        "tasks_attempted_total": total_attempted,
        "tasks_succeeded_total": total_succeeded, "mean_rate": _mean(rates),
        "pooled_rate": _ratio(total_succeeded, total_attempted),
        "median_rate": _median(rates), "seed_sd": sd, "rate_range": (
            max(rates) - min(rates) if rates else None), "worst_seed": {
            "seed_id": worst_row.seed_id, "rate": worst_row.rate,},
        "best_seed": {"seed_id": best_row.seed_id, "rate": best_row.rate,},
        "worst_seed_rate": worst_row.rate, "best_seed_rate": best_row.rate,
        "se_of_mean": se, "se_target": run.se_target, "seeds_needed_total":
            extra["seeds_needed_total"], "extra_seeds_needed":
            extra["extra_seeds_needed"], "extra_seeds_basis": extra["basis"],
        "total_cost": total_cost, "total_tokens": total_tokens,
        "total_exploration_steps": total_steps, "mean_cost_per_seed": _ratio(
            total_cost, seed_count), "mean_tokens_per_seed": _ratio(
            total_tokens, seed_count),
        "mean_exploration_steps_per_seed": _ratio(total_steps, seed_count),
        "cost_per_success": _ratio(total_cost, total_succeeded),
        "tokens_per_success": _ratio(total_tokens, total_succeeded),
        "exploration_steps_per_success": _ratio(total_steps, total_succeeded),
        "min_tasks_per_seed": min(denominators),
        "max_tasks_per_seed": max(denominators), "claimed": {
            "rate": first.claimed_rate, "label": first.claimed_label,
            "headline_seed_ids": (list(first.headline_seed_ids)
                if first.headline_seed_ids is not None else None),},
        "denominators": dict(RATE_DENOMINATORS),}


def _meets_buyer_bar(stats, bar):
    """True, False, or None per buyer bar.

    None means a bar quantity is undefined or
    unsupplied, so meeting the bar cannot be
    verified; it is never read as meeting it.
    """
    checks = {"mean": stats["mean_rate"] + BAR_EPSILON
                >= bar.min_mean_success, "worst_seed": stats["worst_seed_rate"]
                      + BAR_EPSILON >= bar.min_worst_seed_success, "seed_sd": (
            None if stats["seed_sd"] is None else stats["seed_sd"]
                 <= bar.max_seed_sd + BAR_EPSILON), "cost_per_success": (
            True if bar.max_cost_per_success is None else None
            if stats["cost_per_success"] is None else stats["cost_per_success"]
                 <= bar.max_cost_per_success + BAR_EPSILON),}
    if any(value is False for value in checks.values()):
        overall = False
    elif any(value is None for value in checks.values()):
        overall = None
    else:
        overall = True
    return {"checks": checks, "meets": overall}


def _delta(mine, theirs):
    if mine is None or theirs is None:
        return None
    return mine - theirs


def _control_comparisons(stats_by_arm):
    """Each memory arm against its control.

    The matched control is a memory-off arm
    with the same feedback detail when one is
    supplied; otherwise the first memory-off
    arm by name, flagged unmatched because a
    feedback difference then sits inside the
    delta. No control at all gives a named
    entry with every delta None.
    """
    controls = [stats for stats in stats_by_arm.values()
        if not stats["is_memory_arm"]]
    controls.sort(key=lambda stats: stats["arm"])
    out = []
    for arm in sorted(stats_by_arm):
        stats = stats_by_arm[arm]
        if not stats["is_memory_arm"]:
            continue
        matched = [control for control in controls
            if control["feedback_detail"] == stats["feedback_detail"]]
        control = matched[0] if matched else (
            controls[0] if controls else None)
        if control is None:
            out.append({"arm": arm, "control_arm": None,
                "matched_feedback_detail": False, "mean_delta": None,
                "worst_seed_delta": None, "seed_sd_ratio": None,
                "exploration_steps_delta_per_seed": None,
                "cost_delta_per_seed": None, "tokens_delta_per_seed": None,
                "cost_per_success_delta": None,
                "note": "no memory-off control arm "
                        "supplied; memory benefit " "cannot be priced",})
            continue
        sd_ratio = None
        if stats["seed_sd"] is not None and \
                control["seed_sd"] not in (None, 0.0):
            sd_ratio = (stats["seed_sd"] / control["seed_sd"])
        out.append({"arm": arm, "control_arm": control["arm"],
            "matched_feedback_detail": bool(matched), "mean_delta": _delta(
                stats["mean_rate"], control["mean_rate"]),
            "worst_seed_delta": _delta(stats["worst_seed_rate"],
                control["worst_seed_rate"]), "seed_sd_ratio": sd_ratio,
            "exploration_steps_delta_per_seed": _delta(stats[
                        "mean_exploration_steps_" "per_seed"], control[
                        "mean_exploration_steps_" "per_seed"]),
            "cost_delta_per_seed": _delta(stats["mean_cost_per_seed"],
                control["mean_cost_per_seed"]),
            "tokens_delta_per_seed": _delta(stats["mean_tokens_per_seed"],
                control["mean_tokens_per_seed"]),
            "cost_per_success_delta": _delta(stats["cost_per_success"],
                control["cost_per_success"]), "note": (
                "matched memory-off control at " "the same feedback detail"
                if matched else "no memory-off control at the same "
                "feedback detail; delta carries a " "feedback difference"),})
    return out


def _feedback_rank(detail):
    return (FEEDBACK_DETAIL_RANK.get(detail, 99), detail)


def _feedback_pricing(stats_by_arm):
    """Price feedback detail between arm pairs.

    A pair is two arms with the same memory
    mode and different feedback detail,
    ordered from less to more detail. Gain
    per extra cost unit divides the mean-rate
    gain by the extra mean cost per seed; it
    is None when cost is missing on either
    arm or the extra cost is not positive,
    because dividing by a saving or by an
    unsupplied number prices nothing. The
    same rule holds per 1k extra tokens.
    """
    arms = [stats_by_arm[arm] for arm in sorted(stats_by_arm)]
    out = []
    for lower in arms:
        for higher in arms:
            if lower["memory_mode"] != higher["memory_mode"]:
                continue
            if _feedback_rank(lower["feedback_detail"]) >= _feedback_rank(
                        higher["feedback_detail"]):
                continue
            mean_gain = _delta(higher["mean_rate"], lower["mean_rate"])
            worst_gain = _delta(higher["worst_seed_rate"],
                lower["worst_seed_rate"])
            extra_cost = _delta(higher["mean_cost_per_seed"],
                lower["mean_cost_per_seed"])
            extra_tokens = _delta(higher["mean_tokens_per_seed"],
                lower["mean_tokens_per_seed"])
            gain_per_cost = None
            if mean_gain is not None and extra_cost is not None and \
                    extra_cost > 0.0:
                gain_per_cost = mean_gain / extra_cost
            gain_per_1k_tokens = None
            if mean_gain is not None and extra_tokens is not None and \
                    extra_tokens > 0.0:
                gain_per_1k_tokens = mean_gain / (extra_tokens / 1000.0)
            out.append({"memory_mode": lower["memory_mode"],
                "from_arm": lower["arm"], "from_feedback_detail":
                    lower["feedback_detail"], "to_arm": higher["arm"],
                "to_feedback_detail": higher["feedback_detail"],
                "mean_gain": mean_gain, "worst_seed_gain": worst_gain,
                "extra_cost_per_seed": extra_cost,
                "extra_tokens_per_seed": extra_tokens,
                "gain_per_extra_cost_unit": gain_per_cost,
                "gain_per_1k_extra_tokens": gain_per_1k_tokens,
                "cost_per_success_from": lower["cost_per_success"],
                "cost_per_success_to": higher["cost_per_success"],
                "cost_per_success_delta": _delta(higher["cost_per_success"],
                    lower["cost_per_success"]),})
    return out


def _cheapest_meeting_bar(stats_by_arm, bar):
    """Cheapest arm meeting the buyer bar.

    Only arms verified to meet every bar
    quantity and carrying a defined cost per
    success can be cheapest. Arms meeting the
    bar without supplied cost are named as
    unpriced, never priced at zero.
    """
    priced = []
    unpriced = []
    for arm in sorted(stats_by_arm):
        stats = stats_by_arm[arm]
        if stats["buyer_bar"]["meets"] is not True:
            continue
        if stats["cost_per_success"] is None:
            unpriced.append(arm)
        else:
            priced.append(stats)
    cheapest = None
    if priced:
        winner = min(priced, key=lambda stats: (stats["cost_per_success"],
                stats["arm"]))
        cheapest = {"arm": winner["arm"], "cost_per_success":
                winner["cost_per_success"], "mean_rate": winner["mean_rate"],
            "worst_seed_rate": winner["worst_seed_rate"],}
    return {"cheapest_arm_meeting_bar": cheapest,
        "unpriced_arms_meeting_bar": unpriced, "note": (
            "cheapest by cost per success among "
            "arms verified to meet the buyer bar" if cheapest else
            "no arm both meets the buyer bar and " "carries supplied cost"),}


def _ranked(stats_list, key):
    """Competition ranks, descending, ties named.

    Tied arms share a rank; the next rank
    skips. Order inside a tie is by arm name
    so the output is deterministic.
    """
    ordered = sorted(stats_list,
        key=lambda stats: (-stats[key], stats["arm"]))
    out = []
    rank = 0
    previous = None
    for index, stats in enumerate(ordered):
        value = stats[key]
        if previous is None or abs(value - previous) > TIE_EPSILON:
            rank = index + 1
            previous = value
        out.append({"arm": stats["arm"], "value": value, "rank": rank,})
    return out


def _ranking(stats_by_arm):
    """Mean rank versus worst-seed rank.

    Pairwise inversions are discordant pairs:
    one arm ahead on mean, behind on worst
    seed. Kendall tau-b handles ties in
    either ranking explicitly; pairs tied in
    both rankings enter neither tie count.
    Tau is None when its denominator is zero,
    for example every pair tied.
    """
    rankable = []
    unrankable = []
    for arm in sorted(stats_by_arm):
        stats = stats_by_arm[arm]
        if stats["seed_count"] >= MIN_SEEDS_FOR_RANKING:
            rankable.append(stats)
        else:
            unrankable.append({"arm": arm, "seed_count": stats["seed_count"],
                "reason": "fewer than %d seeds; " "worst seed is not a "
                          "spread statement" % MIN_SEEDS_FOR_RANKING,})
    inversions = []
    concordant = 0
    discordant = 0
    tied_mean_only = 0
    tied_worst_only = 0
    tied_both = 0
    for index, first in enumerate(rankable):
        for second in rankable[index + 1:]:
            mean_gap = (first["mean_rate"] - second["mean_rate"])
            worst_gap = (first["worst_seed_rate"] - second["worst_seed_rate"])
            mean_tied = abs(mean_gap) <= TIE_EPSILON
            worst_tied = abs(worst_gap) <= TIE_EPSILON
            if mean_tied and worst_tied:
                tied_both += 1
            elif mean_tied:
                tied_mean_only += 1
            elif worst_tied:
                tied_worst_only += 1
            elif (mean_gap > 0) == (worst_gap > 0):
                concordant += 1
            else:
                discordant += 1
                mean_winner = first if mean_gap > 0 else second
                worst_winner = first if worst_gap > 0 else second
                inversions.append({"mean_winner": mean_winner["arm"],
                    "worst_seed_winner": worst_winner["arm"], "mean_rates": {
                        first["arm"]: first["mean_rate"], second["arm"]:
                            second["mean_rate"],}, "worst_seed_rates": {
                        first["arm"]: first["worst_seed_rate"], second["arm"]:
                            second["worst_seed_rate"],},})
    denominator = math.sqrt((concordant + discordant + tied_mean_only)
        * (concordant + discordant + tied_worst_only))
    tau = None
    if denominator > 0:
        tau = (concordant - discordant) / denominator
    by_mean = _ranked(rankable, "mean_rate")
    by_worst = _ranked(rankable, "worst_seed_rate")
    return {"rankable_arms": [stats["arm"] for stats in rankable],
        "unrankable_arms": unrankable, "by_mean": by_mean,
        "by_worst_seed": by_worst, "best_by_mean": (
            by_mean[0]["arm"] if by_mean else None), "best_by_worst_seed": (
            by_worst[0]["arm"] if by_worst else None),
        "inversions": inversions, "inversion_count": len(inversions),
        "concordant_pairs": concordant, "discordant_pairs": discordant,
        "tied_mean_only_pairs": tied_mean_only,
        "tied_worst_only_pairs": tied_worst_only, "tied_both_pairs": tied_both,
        "kendall_tau": tau, "kendall_tau_form": "tau-b over mean "
                            "rank versus worst-seed " "rank; None when the "
                            "denominator is zero",}


def _matches(claimed, value):
    return value is not None and abs(claimed - value) <= MAX_CLAIM_GAP


def _arm_findings(stats, bar, comparisons):
    """Named blocks and reviews for one arm."""
    blocks = []
    reviews = []
    arm = stats["arm"]
    claimed = stats["claimed"]["rate"]
    label = stats["claimed"]["label"]
    headline_seeds = stats["claimed"]["headline_seed_ids"]
    seed_count = stats["seed_count"]
    mean_rate = stats["mean_rate"]
    worst_rate = stats["worst_seed_rate"]
    best_rate = stats["best_seed_rate"]

    # Buyer bar: failing a declared quantity is
    # a no-go, named per quantity.
    if mean_rate + BAR_EPSILON < bar.min_mean_success:
        blocks.append("below_buyer_mean_bar: arm %r mean "
            "rate %.4f over %d seeds is below the " "buyer minimum mean %.4f"
            % (arm, mean_rate, seed_count, bar.min_mean_success))
    if worst_rate + BAR_EPSILON < bar.min_worst_seed_success:
        blocks.append("below_buyer_worst_seed_bar: arm %r "
            "worst seed %r rate %.4f is below the " "buyer floor %.4f"
            % (arm, stats["worst_seed"]["seed_id"], worst_rate,
               bar.min_worst_seed_success))
    if stats["seed_sd"] is not None and stats["seed_sd"] > bar.max_seed_sd \
                + BAR_EPSILON:
        blocks.append("above_buyer_sd_bar: arm %r seed SD "
            "%.4f over %d seeds exceeds the buyer " "maximum %.4f"
            % (arm, stats["seed_sd"], seed_count, bar.max_seed_sd))
    if bar.max_cost_per_success is not None:
        if stats["cost_per_success"] is None:
            reviews.append("cost_bar_unverifiable: arm %r "
                "carries no supplied cost on every "
                "seed, so the buyer maximum cost "
                "per success %.4f cannot be checked"
                % (arm, bar.max_cost_per_success))
        elif stats["cost_per_success"] > bar.max_cost_per_success \
                + BAR_EPSILON:
            blocks.append("above_buyer_cost_bar: arm %r cost "
                "per success %.4f exceeds the buyer " "maximum %.4f"
                % (arm, stats["cost_per_success"], bar.max_cost_per_success))

    # Auditor seed-count bars.
    if seed_count < MIN_SEEDS_FOR_GO:
        blocks.append("single_seed_go_decision: arm %r ran "
            "%d seed; seed SD is undefined and no "
            "go decision can sign on one seed" % (arm, seed_count))
    elif seed_count < MIN_SEEDS_FOR_READY:
        reviews.append("few_seeds: arm %r ran %d seeds, "
            "below the auditor minimum %d for "
            "READY; seed SD rests on one gap"
            % (arm, seed_count, MIN_SEEDS_FOR_READY))
    if stats["min_tasks_per_seed"] < MIN_TASKS_PER_SEED:
        reviews.append("small_seed_denominator: arm %r has a "
            "seed over %d tasks, below %d; its "
            "per-seed rate moves in coarse steps"
            % (arm, stats["min_tasks_per_seed"], MIN_TASKS_PER_SEED))
    if stats["max_tasks_per_seed"] >= MAX_SEED_DENOMINATOR_RATIO \
            * stats["min_tasks_per_seed"] and seed_count > 1:
        reviews.append("unequal_seed_denominators: arm %r "
            "seed task counts run %d to %d; mean "
            "rate %.4f and pooled rate %.4f " "answer different questions"
            % (arm, stats["min_tasks_per_seed"], stats["max_tasks_per_seed"],
               mean_rate, stats["pooled_rate"]))

    # Control findings for memory arms.
    comparison = None
    for entry in comparisons:
        if entry["arm"] == arm:
            comparison = entry
            break
    if stats["is_memory_arm"] and comparison:
        if comparison["control_arm"] is None:
            if claimed is not None:
                blocks.append("no_control: memory arm %r "
                    "headline %.4f signed with no " "memory-off control arm "
                    "supplied; the memory benefit " "behind the headline is "
                    "unpriced" % (arm, claimed))
            else:
                reviews.append("no_control: memory arm %r "
                    "supplied with no memory-off "
                    "control arm; memory benefit " "cannot be priced" % arm)
        elif not comparison["matched_feedback_detail"]:
            reviews.append("unmatched_control: memory arm %r "
                "control %r differs in feedback "
                "detail, so the delta carries a " "feedback difference"
                % (arm, comparison["control_arm"]))
        if claimed is not None and comparison["mean_delta"] is not None and \
                comparison["mean_delta"] <= 0.0:
            reviews.append("memory_no_mean_gain: memory arm "
                "%r mean delta %+.4f against "
                "control %r while a headline is " "signed"
                % (arm, comparison["mean_delta"], comparison["control_arm"]))
        if comparison["worst_seed_delta"] is not None and comparison[
                    "worst_seed_delta"] < 0.0 and \
                comparison["mean_delta"] is not None \
                and comparison["mean_delta"] > 0.0:
            reviews.append("memory_worst_seed_regression: "
                "memory arm %r gains %+.4f on mean "
                "against control %r but loses " "%.4f on worst seed"
                % (arm, comparison["mean_delta"], comparison["control_arm"],
                   -comparison["worst_seed_delta"]))

    # Headline checks. A claim without a label
    # promises the mean, the generic reading.
    if claimed is not None:
        promised = CLAIM_LABELS.get(label, "mean_rate") if label else \
            "mean_rate"
        if label is not None and label not in CLAIM_LABELS:
            blocks.append("unknown_claimed_label: arm %r "
                "headline label %r is not a label " "this receipt can check"
                % (arm, label))
        matched = [quantity for quantity in _MATCHABLE_QUANTITIES
            if _matches(claimed, stats[quantity])]
        generic_label = label is None or label in (
            "arm_success", "success_rate", "success", "headline")
        if generic_label and _matches(claimed, best_rate) and not _matches(
                claimed, mean_rate):
            blocks.append("best_seed_headline: arm %r "
                "headline %.4f presented as arm "
                "success matches best seed %r rate "
                "%.4f, not mean rate %.4f over %d " "seeds" % (arm, claimed,
                   stats["best_seed"]["seed_id"],
                   best_rate, mean_rate, seed_count))
        if label == "mean" or label in ("mean_success", "typical_seed"):
            for quantity in ("best_seed_rate", "worst_seed_rate",
                             "median_rate"):
                if _matches(claimed, stats[quantity]) and not _matches(
                            claimed, mean_rate):
                    blocks.append("label_conflation: arm %r "
                        "headline %.4f labelled mean "
                        "matches %s %.4f, not mean " "rate %.4f over %d seeds"
                        % (arm, claimed, quantity, stats[quantity], mean_rate,
                           seed_count))
        if headline_seeds is not None:
            unknown = [seed for seed in headline_seeds
                if seed not in stats["seed_ids"]]
            if unknown:
                blocks.append("selected_seed_provenance: arm "
                    "%r headline names seeds %r that "
                    "were not run for the arm" % (arm, unknown))
            elif set(headline_seeds) != set(stats["seed_ids"]):
                blocks.append("selected_seed_provenance: arm "
                    "%r headline computed over seeds "
                    "%r, not all %d seeds run %r" % (arm, list(headline_seeds),
                       seed_count, stats["seed_ids"]))
            if len(headline_seeds) == 1 and seed_count > 1:
                blocks.append("single_seed_headline: arm %r "
                    "headline %.4f computed over one "
                    "seed %r while %d seeds were run" % (arm, claimed,
                       headline_seeds[0], seed_count))
        if seed_count == 1:
            blocks.append("single_seed_headline: arm %r "
                "headline %.4f signed on the only "
                "seed run; no spread exists behind " "it" % (arm, claimed))
        # Mean headline over a collapsed floor.
        mean_headline = (promised == "mean_rate"
            and _matches(claimed, mean_rate))
        if mean_headline and worst_rate + BAR_EPSILON \
                < bar.min_worst_seed_success:
            blocks.append("mean_masks_floor: arm %r mean "
                "headline %.4f signed while worst "
                "seed %r rate %.4f sits below the " "buyer floor %.4f"
                % (arm, claimed, stats["worst_seed"]["seed_id"], worst_rate,
                   bar.min_worst_seed_success))
        # Claimed value against its promised
        # quantity, when no named block above
        # already explains the mismatch.
        promised_value = stats.get(promised)
        if promised == "single_seed_rate":
            promised_value = (stats["per_seed_rates"].get(headline_seeds[0])
                if headline_seeds and len(headline_seeds) == 1 else None)
        explained = any(finding.startswith(("best_seed_headline",
                "label_conflation", "selected_seed_provenance"))
            for finding in blocks)
        if promised_value is not None and not \
                _matches(claimed, promised_value) and not explained:
            blocks.append("claimed_rate_mismatch: arm %r "
                "headline %.4f labelled %r does " "not match measured %s %.4f"
                % (arm, claimed, label or "mean", promised, promised_value))
        elif promised_value is None and promised != "single_seed_rate" and \
                not explained:
            blocks.append("claimed_rate_mismatch: arm %r "
                "headline %.4f labelled %r but %s "
                "is undefined over %d seeds" % (arm, claimed, label, promised,
                   seed_count))
        if not matched and not explained and promised_value is not None and \
                _matches(claimed, promised_value):
            pass
    return blocks, reviews


@dataclass
class SeedSpreadReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK over
    the whole comparison; arm_verdicts carries
    the go / no-go verdict per arm. blocks and
    reviews are named findings with the counts
    and denominators behind them. stats
    carries every recomputed quantity.
    """

    name: str
    verdict: str
    synthetic: bool
    buyer_bar: dict
    stats: dict
    arm_verdicts: dict = field(default_factory=dict)
    blocks: list = field(default_factory=list)
    reviews: list = field(default_factory=list)

    def to_dict(self):
        return {"name": self.name, "verdict": self.verdict,
            "synthetic": self.synthetic, "buyer_bar": dict(self.buyer_bar),
            "arm_verdicts": dict(self.arm_verdicts), "stats": self.stats,
            "blocks": list(self.blocks), "reviews": list(self.reviews),
            "prior_art": [dict(entry) for entry in PRIOR_ART_REGISTRY],}

    def __getitem__(self, key):
        return self.to_dict()[key]


def audit_seed_spread(run, buyer_bar=None, name=None):
    """Audit one supplied comparison.

    Accepts a SeedSpreadRun, a list of rows
    (SeedRow or dict), or a run dict. Verdict
    is BLOCK when any arm blocks, else REVIEW
    when any arm or the comparison reviews,
    else READY. An empty comparison blocks:
    there is nothing to sign.
    """
    run = _as_run(run, buyer_bar=buyer_bar, name=name)
    bar = run.buyer_bar
    arms = _arm_rows(run)
    stats_by_arm = {}
    for arm in sorted(arms):
        stats = _arm_stats(run, arm, arms[arm])
        stats["buyer_bar"] = _meets_buyer_bar(stats, bar)
        stats_by_arm[arm] = stats
    comparisons = _control_comparisons(stats_by_arm)
    pricing = _feedback_pricing(stats_by_arm)
    cheapest = _cheapest_meeting_bar(stats_by_arm, bar)
    ranking = _ranking(stats_by_arm)

    blocks = []
    reviews = []
    arm_verdicts = {}
    if not stats_by_arm:
        blocks.append("empty_comparison: no (arm, seed) rows "
            "supplied; there is nothing to sign")
    for arm in sorted(stats_by_arm):
        stats = stats_by_arm[arm]
        arm_blocks, arm_reviews = _arm_findings(stats, bar, comparisons)
        stats["blocks"] = arm_blocks
        stats["reviews"] = arm_reviews
        if arm_blocks:
            arm_verdict = "BLOCK"
        elif arm_reviews:
            arm_verdict = "REVIEW"
        else:
            arm_verdict = "READY"
        stats["verdict"] = arm_verdict
        arm_verdicts[arm] = arm_verdict
        blocks.extend(arm_blocks)
        reviews.extend(arm_reviews)
    if ranking["inversion_count"]:
        reviews.append("ranking_inversion: %d arm pair(s) "
            "rank one way by mean and the other "
            "by worst seed; best by mean %r, best "
            "by worst seed %r, Kendall tau %s" % (ranking["inversion_count"],
               ranking["best_by_mean"], ranking["best_by_worst_seed"],
               ("%.4f" % ranking["kendall_tau"])
               if ranking["kendall_tau"] is not None else "undefined"))
    for entry in pricing:
        if entry["mean_gain"] is not None and entry["mean_gain"] <= 0.0 and \
                entry["extra_cost_per_seed"] is not None and entry[
                    "extra_cost_per_seed"] > 0.0:
            reviews.append("feedback_detail_no_gain: arm %r "
                "(%s) gains %+.4f mean over arm %r "
                "(%s) for %+.4f extra cost per " "seed" % (entry["to_arm"],
                   entry["to_feedback_detail"], entry["mean_gain"],
                   entry["from_arm"], entry["from_feedback_detail"],
                   entry["extra_cost_per_seed"]))

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    stats = {"arm_count": len(stats_by_arm), "row_count": len(run.rows),
        "arms": stats_by_arm, "control_comparisons": comparisons,
        "feedback_pricing": pricing, "cheapest": cheapest, "ranking": ranking,
        "buyer_bar": bar.to_dict(), "auditor_bars": {"min_seeds_for_ready":
                MIN_SEEDS_FOR_READY, "min_seeds_for_go": MIN_SEEDS_FOR_GO,
            "min_seeds_for_ranking": MIN_SEEDS_FOR_RANKING,
            "min_tasks_per_seed": MIN_TASKS_PER_SEED,
            "max_claim_gap": MAX_CLAIM_GAP,
            "note": "auditor and buyer bars, not " "paper findings",},
        "se_target": run.se_target, "denominators": dict(RATE_DENOMINATORS),}
    return SeedSpreadReceipt(name=run.name, verdict=verdict,
        synthetic=run.synthetic, buyer_bar=bar.to_dict(), stats=stats,
        arm_verdicts=arm_verdicts, blocks=blocks, reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_seed_spread


def arm_breakdown(run, buyer_bar=None):
    """Per-arm recomputed rates and verdicts."""
    return audit_seed_spread(run, buyer_bar=buyer_bar).stats["arms"]


def rank_arms(run, buyer_bar=None):
    """Mean versus worst-seed rankings."""
    return audit_seed_spread(run, buyer_bar=buyer_bar).stats["ranking"]


def summary(receipt):
    """One-line-per-arm plain summary."""
    lines = ["%s: %s (synthetic=%s)" % (receipt.name, receipt.verdict,
           receipt.synthetic)]
    for arm in sorted(receipt.stats["arms"]):
        stats = receipt.stats["arms"][arm]
        sd = stats["seed_sd"]
        lines.append("%s [%s/%s] %s mean %.4f worst %.4f "
            "best %.4f sd %s over %d seeds" % (arm, stats["memory_mode"],
               stats["feedback_detail"], stats["verdict"], stats["mean_rate"],
               stats["worst_seed_rate"], stats["best_seed_rate"],
               ("%.4f" % sd) if sd is not None else "undefined",
               stats["seed_count"]))
    return "\n".join(lines)


def _synthetic_arm(arm, memory_mode, feedback_detail, successes,
                   attempted=100, cost=None, tokens=None, steps=None,
                   claimed_rate=None, claimed_label=None,
                   headline_seed_ids=None):
    """Deterministic synthetic rows for one arm.

    successes is one count per seed, in seed
    order s1, s2, ...; every rate in a
    reference arm is exact by construction
    and re-checkable by hand.
    """
    rows = []
    for index, count in enumerate(successes):
        rows.append(SeedRow(arm=arm, memory_mode=memory_mode,
            feedback_detail=feedback_detail, seed_id="s%d" % (index + 1),
            tasks_attempted=attempted, tasks_succeeded=count, tokens=tokens,
            cost=cost, exploration_steps=steps, claimed_rate=claimed_rate,
            claimed_label=claimed_label, headline_seed_ids=headline_seed_ids))
    return rows


def _control_rows(successes=(70, 72, 68), feedback_detail="binary"):
    return _synthetic_arm("control", "none", feedback_detail,
        list(successes), cost=100.0, tokens=10000.0, steps=500.0)


def reference_arms():
    """Synthetic reference scenarios.

    Each entry is one supplied comparison
    (one or more arms) with round counts.
    Tests pin the verdict and headline numbers
    of every scenario. Labelled synthetic;
    not measurements of any model.
    """
    return [SeedSpreadRun(name="clean_memory_beats_control",
            rows=_control_rows() + _synthetic_arm(
                "memory_external", "external", "binary", [82, 84, 80],
                cost=120.0, tokens=9000.0, steps=350.0, claimed_rate=0.82,
                claimed_label="mean"), synthetic=True), SeedSpreadRun(
            name="path_dependent_memory", rows=_synthetic_arm(
                "control", "none", "binary", [70, 71, 69], cost=100.0,
                tokens=10000.0, steps=500.0) + _synthetic_arm(
                "memory_file_store", "file_store", "binary", [95, 95, 40],
                cost=130.0, tokens=11000.0, steps=300.0,
                claimed_rate=230.0 / 300.0, claimed_label="mean"),
            synthetic=True), SeedSpreadRun(name="best_seed_headline",
            rows=_synthetic_arm("control", "none", "binary",
                [70, 70, 70], cost=100.0, tokens=10000.0, steps=500.0)
            + _synthetic_arm("memory_external", "external",
                "binary", [88, 72, 64], cost=120.0, tokens=9000.0,
                steps=350.0, claimed_rate=0.88, claimed_label="arm_success"),
            synthetic=True), SeedSpreadRun(name="single_seed_arm",
            rows=_synthetic_arm("solo", "none", "binary", [85],
                cost=100.0, tokens=10000.0, steps=500.0, claimed_rate=0.85,
                claimed_label="arm_success"), synthetic=True), SeedSpreadRun(
            name="no_control_memory_claim", rows=_synthetic_arm(
                "memory_external", "external", "detailed", [82, 84, 80],
                cost=160.0, tokens=16000.0, steps=300.0, claimed_rate=0.82,
                claimed_label="mean"), synthetic=True), SeedSpreadRun(
            name="feedback_pricing_pair", rows=_synthetic_arm(
                "feedback_binary", "none", "binary", [70, 72, 68], cost=100.0,
                tokens=10000.0, steps=500.0) + _synthetic_arm(
                "feedback_detailed", "none", "detailed", [78, 80, 76],
                cost=160.0, tokens=16000.0, steps=520.0), synthetic=True),
        SeedSpreadRun(name="ranking_inversion_pair", rows=_synthetic_arm(
                "steady", "none", "binary", [76, 75, 74], cost=100.0,
                tokens=10000.0, steps=500.0) + _synthetic_arm(
                "spiky", "none", "binary", [95, 85, 60], cost=100.0,
                tokens=10000.0, steps=500.0),
            buyer_bar=BuyerBar(max_seed_sd=0.20), synthetic=True),
        SeedSpreadRun(name="honest_wide_spread_above_floor",
            rows=_synthetic_arm("wide", "none", "binary",
                [65, 85, 100], cost=100.0, tokens=10000.0, steps=500.0,
                claimed_rate=250.0 / 300.0, claimed_label="mean"),
            buyer_bar=BuyerBar(max_seed_sd=0.20), synthetic=True),
        SeedSpreadRun(name="selected_seed_headline",
            rows=_control_rows() + _synthetic_arm(
                "memory_external", "external", "binary", [82, 84, 80],
                cost=120.0, tokens=9000.0, steps=350.0, claimed_rate=0.83,
                claimed_label="mean", headline_seed_ids=("s1", "s2")),
            synthetic=True), SeedSpreadRun(name="label_conflation_median",
            rows=_control_rows() + _synthetic_arm(
                "memory_external", "external", "binary", [100, 80, 65],
                cost=120.0, tokens=9000.0, steps=350.0, claimed_rate=0.80,
                claimed_label="mean"), buyer_bar=BuyerBar(max_seed_sd=0.20),
            synthetic=True),]


# Family-style alias.
reference_runs = reference_arms


def labeled_rows(date="2026-12-29"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying
    the verdict, per-arm key rates, and the
    comparison quantities the receipt
    computed. Synthetic throughout.
    """
    rows = []
    for run in reference_arms():
        receipt = audit_seed_spread(run)
        arms = {}
        for arm in sorted(receipt.stats["arms"]):
            stats = receipt.stats["arms"][arm]
            arms[arm] = {"memory_mode": stats["memory_mode"],
                "feedback_detail": stats["feedback_detail"],
                "seed_count": stats["seed_count"],
                "mean_rate": stats["mean_rate"], "worst_seed_rate":
                    stats["worst_seed_rate"], "best_seed_rate":
                    stats["best_seed_rate"],
                "median_rate": stats["median_rate"],
                "seed_sd": stats["seed_sd"], "cost_per_success":
                    stats["cost_per_success"], "extra_seeds_needed":
                    stats["extra_seeds_needed"], "verdict": stats["verdict"],}
        ranking = receipt.stats["ranking"]
        cheapest = receipt.stats["cheapest"]["cheapest_arm_meeting_bar"]
        rows.append({"module": "seed_spread_receipt", "scenario": run.name,
            "synthetic": True, "verdict": receipt.verdict,
            "arm_verdicts": receipt.arm_verdicts,
            "buyer_bar": receipt.buyer_bar, "arms": arms,
            "control_comparisons": receipt.stats["control_comparisons"],
            "feedback_pricing": receipt.stats["feedback_pricing"],
            "cheapest_arm_meeting_bar": cheapest, "ranking_inversions":
                ranking["inversion_count"],
            "kendall_tau": ranking["kendall_tau"],
            "best_by_mean": ranking["best_by_mean"], "best_by_worst_seed":
                ranking["best_by_worst_seed"], "unrankable_arms": [
                entry["arm"] for entry in ranking["unrankable_arms"]],
            "blocks": receipt.blocks, "reviews": receipt.reviews, "date": date,
       })
    return rows


__all__ = ["SeedRow", "BuyerBar", "SeedSpreadRun",
    "SeedSpreadReceipt", "audit_seed_spread",
    "audit_run", "arm_breakdown", "rank_arms", "summary", "reference_arms",
    "reference_runs", "labeled_rows", "seeds_needed_for_se",
    "RATE_DENOMINATORS", "PRIOR_ART_REGISTRY",
    "CLAIM_LABELS", "CONTROL_MEMORY_MODE", "FEEDBACK_DETAIL_RANK",
    "MIN_SEEDS_FOR_READY", "MIN_SEEDS_FOR_GO", "MIN_SEEDS_FOR_RANKING",
    "DEFAULT_SE_TARGET",]
