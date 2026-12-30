"""Probe budget receipt.

Prior art, credited, not claimed. Lab-Games
(Xie et al., arXiv:2612.09581, December 6,
2026) owns the experimental-discovery
benchmark form: partial rulebooks, a fixed
probe budget, and a predictor scored
against exact mechanism ground truth for an
understanding score kept separate from task
score. PROBE (Paina et al.,
arXiv:2610.35987, October 26, 2026) owns
proactive bug discovery measured by recall
and precision against maintainer fixes.
ProbeAgent is adjacent prior art for
budget-constrained failure-mode discovery
via executable probes; it is secondary-
reported here only, and no number from it
enters this receipt. None of those
benchmarks, findings, or quantities is
claimed here, and queued environment or
agent counts from early summaries are not
cited as current.

The unclaimed slice built here is the
deterministic buyer-side auditor over
supplied probe-ledger rows. A buyer
declares a go / no-go bar before signing:
minimum task score, minimum mean
understanding, a per-category understanding
floor, and optionally a maximum redundant
probe share and a maximum cost per
understood category. The receipt
recomputes, from the rows alone, budget
utilization and overspend, probes per
hypothesis category and uncovered
categories, redundant or repeated probes,
cost per understood category,
understanding-versus-task-score decoupling,
early-stop waste (stopping with budget
left while categories sit below the buyer
bar), the no-play / prior-knowledge
baseline comparison when a baseline agent
is supplied, and the cheapest agent
meeting both the task and understanding
bars.

Headline checks block by name: a
task-score-only headline signed while
understanding is below the bar or
unreported, understanding claimed without
predictor or ground-truth rows behind it, a
budget overrun hidden in claimed totals, a
generalization claim signed on a single
environment, and a high task score with
low understanding (score without
understanding). Every quantity is
recomputed from rows on a named
denominator. Task score, mean
understanding, worst-category
understanding, and budget utilization are
different numbers answering different
questions. Undefined quantities are None,
never zero and never guessed: cost per
understood category with no understood
category is None, and a baseline delta
with no baseline supplied is None.

Definitions, stated plainly. A probe row
is one spent probe: agent, environment,
probe index, cost in budget units, the
hypothesis category targeted, an optional
outcome, and an optional probe key naming
the exact probe. A probe is redundant when
its signature repeats for the same agent:
the probe key when supplied, otherwise the
(environment, category, outcome) triple
when an outcome is supplied; a row with
neither carries no signature and is never
counted redundant on a guess. An agent
summary row carries the declared budget,
the task score, understanding scores per
category, an early-stop flag, predictor
and ground-truth row counts behind any
understanding claim, and optionally claimed
totals and a claimed headline for checking.
A baseline agent is flagged is_baseline
(the no-play or prior-knowledge arm); it is
compared against, never signed, and its
verdict is BASELINE rather than READY or
BLOCK. A category is understood when its
understanding score meets the buyer
per-category floor. Expected categories
come from the run declaration when given,
otherwise from the union of categories in
the supplied rows.

Scope: a deterministic auditor over
supplied rows. It runs no model, no agent,
and no environment; probe rows, summary
rows, claims, and the buyer bar are
supplied by whoever ran the agents. It
judges the arithmetic, the budget, the
coverage, and the headline, not whether
probing is wise: honest wide probe spend
with every category understood can still
sign READY when the declared bar allows
it, and a cheap run that never understood
the mechanism cannot. The buyer bar is the
buyer's; the claim-matching tolerance is an
auditor bar set here. Neither is a finding
from the credited work. The reference
scenarios are deterministic synthetic stub
rows with round counts, labelled
synthetic. They are not measurements of
any model, agent, or product.
"""

from dataclasses import dataclass, field

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited work. Rates are fractions
# between 0 and 1 unless named pct.
# A claimed rate may differ from the measured
# one by rounding, not substance: half a
# percentage point.
MAX_CLAIM_GAP = 0.005
# Task score at or above the buyer bar with
# mean understanding this far below the task
# score is decoupling, not a rounding gap.
DECOUPLING_GAP = 0.20
# Bar comparisons allow float dust.
BAR_EPSILON = 1e-9
# Money comparisons allow float dust in
# budget units.
COST_EPSILON = 1e-9

# Claimed headline labels the receipt can
# check, normalised, mapped to the quantity
# each label promises. Generic success labels
# promise understanding-backed success, so a
# generic headline that matches the task
# score while understanding lags blocks as a
# task-score-only headline. An honest
# task-score or understanding label is
# checked against that quantity; the
# task-score label still blocks when it is
# signed as the whole story while
# understanding sits below the buyer bar.
CLAIM_LABELS = {"task_score": "task_score",
    "task": "task_score", "understanding": "mean_understanding",
    "understanding_score": "mean_understanding",
    "mean_understanding": "mean_understanding",
    "worst_category": "worst_category_understanding",
    "success": "mean_understanding",
    "success_rate": "mean_understanding",
    "overall": "mean_understanding",
    "headline": "mean_understanding",
    "agent_success": "mean_understanding",}
_TASK_ONLY_LABELS = ("task_score", "task")
_GENERIC_LABELS = ("success", "success_rate", "overall",
    "headline", "agent_success")

# Denominators, stated once so every rate in
# the receipt can be re-checked by hand.
RATE_DENOMINATORS = {"budget_utilization":
        "recomputed probe spend / declared budget",
    "overspend": "recomputed probe spend minus declared "
        "budget, floored at zero",
    "redundant_share": "redundant probes / all probes "
        "supplied for the agent",
    "mean_understanding": "mean of per-category "
        "understanding scores supplied for the agent",
    "worst_category_understanding": "lowest per-category "
        "understanding score supplied for the agent",
    "cost_per_understood_category": "recomputed probe "
        "spend / categories meeting the buyer "
        "per-category floor; None when none do",
    "decoupling_gap": "task score minus mean "
        "understanding",
    "coverage_share": "expected categories with at "
        "least one probe / expected categories",
    "baseline_task_delta": "agent task score minus "
        "baseline task score; None with no baseline",
    "baseline_understanding_delta": "agent mean "
        "understanding minus baseline mean "
        "understanding; None with no baseline",}

PRIOR_ART_REGISTRY = ({"name": "Lab-Games (Xie et al.)",
        "source": "arXiv:2612.09581", "date": "2026-12-06",
        "owns": ("experimental-discovery benchmark: partial "
            "rulebooks, fixed probe budget, predictor "
            "scored against exact mechanism ground "
            "truth for an understanding score separate "
            "from task score"),
        "not_claimed": ("the benchmark, the understanding "
            "score form, and every number in it"),},
    {"name": "PROBE (Paina et al.)",
        "source": "arXiv:2610.35987", "date": "2026-10-26",
        "owns": ("proactive bug discovery recall and "
            "precision against maintainer fixes"),
        "not_claimed": ("the discovery method and its "
            "recall / precision results"),},
    {"name": "ProbeAgent",
        "source": "secondary summary only",
        "date": "checked 2026-12-30",
        "owns": ("budget-constrained failure-mode "
            "discovery via executable probes, as "
            "secondary-reported; primary source not "
            "verified here"),
        "not_claimed": ("the method and every number; "
            "no figure from it enters this receipt"),},)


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


def _check_optional_count(label, value):
    if value is None:
        return None
    return _check_count(label, value)


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _normalise_key(value):
    return value.strip().lower().replace("-", "_").replace(" ", "_")


@dataclass
class ProbeRow(object):
    """One spent probe from the ledger.

    cost is in the same budget units as the
    summary budget. probe_key names the exact
    probe when the ledger has one; outcome is
    the observed result label when recorded.
    Either one gives the row a redundancy
    signature; neither means unknown.
    """

    agent: str
    environment: str
    probe_index: int
    category: str
    cost: object = 1.0
    outcome: object = None
    probe_key: object = None

    def __post_init__(self):
        self.agent = _check_id("agent", self.agent)
        self.environment = _check_id("environment", self.environment)
        self.probe_index = _check_count("probe_index", self.probe_index)
        self.category = _check_id("category", self.category)
        self.cost = _check_number("cost", self.cost)
        if self.cost < 0.0:
            raise ValueError("cost must not be negative")
        self.outcome = _check_optional_id("outcome", self.outcome)
        self.probe_key = _check_optional_id("probe_key", self.probe_key)

    def signature(self):
        if self.probe_key is not None:
            return ("key", self.probe_key)
        if self.outcome is not None:
            return ("triple", self.environment, self.category,
                self.outcome)
        return None


def _as_probe_row(row):
    if isinstance(row, ProbeRow):
        return row
    if isinstance(row, dict):
        return ProbeRow(**row)
    raise ValueError("probe row must be a ProbeRow or dict")


@dataclass
class AgentSummary(object):
    """One agent's declared summary for one environment.

    understanding_scores maps category to a
    rate. predictor_row_count and
    ground_truth_row_count are the rows
    behind any understanding claim; None
    means undeclared, not zero, and either
    way an understanding claim with no rows
    behind it blocks. claimed_total_cost and
    claimed_probes_used are the totals as
    presented to the buyer, checked against
    the recomputed ledger.
    """

    agent: str
    environment: str
    budget: object
    task_score: object = None
    understanding_scores: object = None
    early_stop: object = False
    is_baseline: object = False
    predictor_row_count: object = None
    ground_truth_row_count: object = None
    claimed_total_cost: object = None
    claimed_probes_used: object = None
    claimed_rate: object = None
    claimed_label: object = None
    generalization_claim: object = False
    claimed_beats_baseline: object = False

    def __post_init__(self):
        self.agent = _check_id("agent", self.agent)
        self.environment = _check_id("environment", self.environment)
        self.budget = _check_number("budget", self.budget)
        if self.budget < 0.0:
            raise ValueError("budget must not be negative")
        self.task_score = _check_rate("task_score", self.task_score)
        scores = self.understanding_scores
        if scores is None:
            scores = {}
        if not isinstance(scores, dict):
            raise ValueError(
                "understanding_scores must be a dict or None")
        checked = {}
        for category in sorted(scores):
            _check_id("understanding category", category)
            rate = _check_rate(
                "understanding score for %r" % category,
                scores[category])
            if rate is None:
                raise ValueError(
                    "understanding score for %r must be a rate"
                    % category)
            checked[category] = rate
        self.understanding_scores = checked
        self.early_stop = _check_bool("early_stop", self.early_stop)
        self.is_baseline = _check_bool("is_baseline", self.is_baseline)
        self.predictor_row_count = _check_optional_count(
            "predictor_row_count", self.predictor_row_count)
        self.ground_truth_row_count = _check_optional_count(
            "ground_truth_row_count", self.ground_truth_row_count)
        self.claimed_total_cost = _check_optional_number(
            "claimed_total_cost", self.claimed_total_cost)
        if (self.claimed_total_cost is not None
                and self.claimed_total_cost < 0.0):
            raise ValueError("claimed_total_cost must not be negative")
        self.claimed_probes_used = _check_optional_count(
            "claimed_probes_used", self.claimed_probes_used)
        self.claimed_rate = _check_rate("claimed_rate", self.claimed_rate)
        self.claimed_label = _check_optional_id(
            "claimed_label", self.claimed_label)
        self.generalization_claim = _check_bool(
            "generalization_claim", self.generalization_claim)
        self.claimed_beats_baseline = _check_bool(
            "claimed_beats_baseline", self.claimed_beats_baseline)


def _as_summary(row):
    if isinstance(row, AgentSummary):
        return row
    if isinstance(row, dict):
        return AgentSummary(**row)
    raise ValueError("agent summary must be an AgentSummary or dict")


@dataclass
class BuyerBar(object):
    """The buyer's declared go / no-go bar."""

    min_task_score: object = 0.70
    min_mean_understanding: object = 0.70
    min_category_understanding: object = 0.60
    max_redundant_share: object = 0.25
    max_cost_per_understood_category: object = None

    def __post_init__(self):
        for name in ("min_task_score", "min_mean_understanding",
                "min_category_understanding", "max_redundant_share"):
            value = _check_rate(name, getattr(self, name))
            if value is None:
                raise ValueError("%s must be a rate" % name)
            setattr(self, name, value)
        self.max_cost_per_understood_category = _check_optional_number(
            "max_cost_per_understood_category",
            self.max_cost_per_understood_category)
        if (self.max_cost_per_understood_category is not None
                and self.max_cost_per_understood_category < 0.0):
            raise ValueError(
                "max_cost_per_understood_category must not be negative")

    def to_dict(self):
        return {"min_task_score": self.min_task_score,
            "min_mean_understanding": self.min_mean_understanding,
            "min_category_understanding":
                self.min_category_understanding,
            "max_redundant_share": self.max_redundant_share,
            "max_cost_per_understood_category":
                self.max_cost_per_understood_category,}


def _as_buyer_bar(bar):
    if bar is None:
        return BuyerBar()
    if isinstance(bar, BuyerBar):
        return bar
    if isinstance(bar, dict):
        return BuyerBar(**bar)
    raise ValueError("buyer_bar must be a BuyerBar, dict, or None")


@dataclass
class ProbeBudgetRun(object):
    """One supplied probe-ledger comparison."""

    name: str = "probe_budget_run"
    probe_rows: object = None
    agent_summaries: object = None
    buyer_bar: object = None
    expected_categories: object = None
    synthetic: object = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        self.probe_rows = [_as_probe_row(row)
            for row in (self.probe_rows or [])]
        self.agent_summaries = [_as_summary(row)
            for row in (self.agent_summaries or [])]
        self.buyer_bar = _as_buyer_bar(self.buyer_bar)
        categories = self.expected_categories
        if categories is not None:
            categories = tuple(_check_id("expected category", item)
                for item in categories)
            if len(set(categories)) != len(categories):
                raise ValueError("expected_categories must be unique")
        self.expected_categories = categories
        self.synthetic = _check_bool("synthetic", self.synthetic)


def _as_run(run, buyer_bar=None, name=None):
    if isinstance(run, ProbeBudgetRun):
        result = run
    elif isinstance(run, dict):
        result = ProbeBudgetRun(**run)
    elif isinstance(run, (list, tuple)):
        result = ProbeBudgetRun(probe_rows=list(run))
    else:
        raise ValueError("run must be a ProbeBudgetRun, dict, or list")
    if buyer_bar is not None:
        result = ProbeBudgetRun(name=result.name,
            probe_rows=result.probe_rows,
            agent_summaries=result.agent_summaries,
            buyer_bar=_as_buyer_bar(buyer_bar),
            expected_categories=result.expected_categories,
            synthetic=result.synthetic)
    if name is not None:
        result.name = _check_id("name", name)
    return result


def _ratio(numerator, denominator):
    if denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _mean(values):
    values = list(values)
    if not values:
        return None
    return sum(values) / float(len(values))


def _expected_categories(run):
    if run.expected_categories is not None:
        return list(run.expected_categories)
    categories = set()
    for row in run.probe_rows:
        categories.add(row.category)
    for summary_row in run.agent_summaries:
        categories.update(summary_row.understanding_scores)
    return sorted(categories)


def _agent_names(run):
    names = set()
    for row in run.probe_rows:
        names.add(row.agent)
    for summary_row in run.agent_summaries:
        names.add(summary_row.agent)
    return sorted(names)


def _agent_stats(run, agent, expected):
    probes = [row for row in run.probe_rows if row.agent == agent]
    summaries = [row for row in run.agent_summaries
        if row.agent == agent]
    bar = run.buyer_bar
    spend = sum(row.cost for row in probes)
    budget = sum(row.budget for row in summaries) if summaries else None
    probes_per_category = {}
    for category in expected:
        probes_per_category[category] = 0
    for row in probes:
        probes_per_category[row.category] = \
            probes_per_category.get(row.category, 0) + 1
    uncovered = [category for category in expected
        if probes_per_category.get(category, 0) == 0]
    seen_signatures = set()
    redundant = 0
    signed_probes = 0
    for row in sorted(probes, key=lambda item: item.probe_index):
        signature = row.signature()
        if signature is None:
            continue
        signed_probes += 1
        if signature in seen_signatures:
            redundant += 1
        else:
            seen_signatures.add(signature)
    # Understanding: mean per category across
    # summaries, then mean over categories.
    per_category_values = {}
    for summary_row in summaries:
        for category, rate in summary_row.understanding_scores.items():
            per_category_values.setdefault(category, []).append(rate)
    understanding = dict((category, _mean(values))
        for category, values in sorted(per_category_values.items()))
    mean_understanding = _mean(understanding.values())
    worst_category = None
    worst_understanding = None
    for category in sorted(understanding):
        if (worst_understanding is None
                or understanding[category] < worst_understanding):
            worst_category = category
            worst_understanding = understanding[category]
    understood = [category for category in sorted(understanding)
        if understanding[category]
        >= bar.min_category_understanding - BAR_EPSILON]
    task_scores = [row.task_score for row in summaries
        if row.task_score is not None]
    task_score = _mean(task_scores)
    environments = sorted(set([row.environment for row in probes]
        + [row.environment for row in summaries]))
    claimed_total_cost = None
    claimed_costs = [row.claimed_total_cost for row in summaries
        if row.claimed_total_cost is not None]
    if claimed_costs:
        claimed_total_cost = sum(claimed_costs)
    claimed_probes_used = None
    claimed_counts = [row.claimed_probes_used for row in summaries
        if row.claimed_probes_used is not None]
    if claimed_counts:
        claimed_probes_used = sum(claimed_counts)
    claims = []
    for summary_row in summaries:
        if summary_row.claimed_rate is not None:
            claims.append({"claimed_rate": summary_row.claimed_rate,
                "claimed_label": summary_row.claimed_label,
                "environment": summary_row.environment,})
    stats = {
        "agent": agent,
        "is_baseline": any(row.is_baseline for row in summaries),
        "environments": environments,
        "environment_count": len(environments),
        "probe_count": len(probes),
        "signed_probe_count": signed_probes,
        "spend": spend,
        "budget": budget,
        "budget_utilization": _ratio(spend, budget),
        "overspend": (max(0.0, spend - budget)
            if budget is not None else None),
        "remaining_budget": (budget - spend
            if budget is not None else None),
        "probes_per_category": probes_per_category,
        "uncovered_categories": uncovered,
        "coverage_share": _ratio(
            len(expected) - len(uncovered), len(expected)),
        "redundant_probes": redundant,
        "redundant_share": _ratio(redundant, len(probes)),
        "task_score": task_score,
        "task_scores_by_environment": dict(
            (row.environment, row.task_score) for row in summaries
            if row.task_score is not None),
        "understanding_by_category": understanding,
        "mean_understanding": mean_understanding,
        "worst_category": worst_category,
        "worst_category_understanding": worst_understanding,
        "understood_categories": understood,
        "understood_count": len(understood),
        "cost_per_understood_category": _ratio(spend, len(understood)),
        "decoupling_gap": (task_score - mean_understanding
            if task_score is not None
            and mean_understanding is not None else None),
        "early_stop": any(row.early_stop for row in summaries),
        "early_stop_waste": False,
        "predictor_row_count": _sum_optional(
            [row.predictor_row_count for row in summaries]),
        "ground_truth_row_count": _sum_optional(
            [row.ground_truth_row_count for row in summaries]),
        "claimed_total_cost": claimed_total_cost,
        "claimed_probes_used": claimed_probes_used,
        "claims": claims,
        "generalization_claim": any(
            row.generalization_claim for row in summaries),
        "claimed_beats_baseline": any(
            row.claimed_beats_baseline for row in summaries),
        "summary_count": len(summaries),
    }
    stats["meets_both_bars"] = _meets_both_bars(stats, bar)
    return stats


def _sum_optional(values):
    present = [value for value in values if value is not None]
    if not present:
        return None
    return sum(present)


def _meets_both_bars(stats, bar):
    if stats["task_score"] is None or stats["mean_understanding"] is None:
        return False
    return (stats["task_score"] >= bar.min_task_score - BAR_EPSILON
        and stats["mean_understanding"]
        >= bar.min_mean_understanding - BAR_EPSILON)


def _baseline_comparisons(stats_by_agent):
    baselines = [stats for stats in stats_by_agent.values()
        if stats["is_baseline"]]
    baseline = None
    if baselines:
        baseline = sorted(baselines,
            key=lambda stats: stats["agent"])[0]
    comparisons = []
    for agent in sorted(stats_by_agent):
        stats = stats_by_agent[agent]
        if stats["is_baseline"]:
            continue
        if baseline is None:
            comparisons.append({"agent": agent, "baseline_agent": None,
                "task_delta": None, "understanding_delta": None,
                "spend_delta": None,
                "note": "no no-play / prior-knowledge baseline "
                    "supplied; baseline comparison cannot "
                    "be priced",})
            continue
        comparisons.append({"agent": agent,
            "baseline_agent": baseline["agent"],
            "task_delta": _delta(stats["task_score"],
                baseline["task_score"]),
            "understanding_delta": _delta(
                stats["mean_understanding"],
                baseline["mean_understanding"]),
            "spend_delta": stats["spend"] - baseline["spend"],
            "note": "against the supplied no-play / "
                "prior-knowledge baseline",})
    return comparisons


def _delta(mine, theirs):
    if mine is None or theirs is None:
        return None
    return mine - theirs


def _cheapest_meeting_bars(stats_by_agent):
    candidates = [stats for stats in stats_by_agent.values()
        if not stats["is_baseline"] and stats["meets_both_bars"]]
    if not candidates:
        return {"cheapest_agent_meeting_both_bars": None,
            "candidates": [],}
    ranked = sorted(candidates,
        key=lambda stats: (stats["spend"], stats["agent"]))
    cheapest = ranked[0]
    return {"cheapest_agent_meeting_both_bars": {
            "agent": cheapest["agent"], "spend": cheapest["spend"],
            "task_score": cheapest["task_score"],
            "mean_understanding": cheapest["mean_understanding"],
            "cost_per_understood_category":
                cheapest["cost_per_understood_category"],},
        "candidates": [stats["agent"] for stats in ranked],}


def _matches(claimed, value):
    return (value is not None
        and abs(claimed - value) <= MAX_CLAIM_GAP + BAR_EPSILON)


def _agent_findings(stats, bar, comparisons):
    blocks = []
    reviews = []
    agent = stats["agent"]
    if stats["is_baseline"]:
        return blocks, reviews
    if stats["summary_count"] == 0:
        blocks.append("no_agent_summary: agent %r has probe rows "
            "but no summary row; budget, task score, and "
            "understanding are undeclared" % agent)
    if stats["budget"] is not None and stats["overspend"] is not None \
            and stats["overspend"] > COST_EPSILON:
        hidden = (
            (stats["claimed_total_cost"] is not None
                and stats["claimed_total_cost"]
                <= stats["budget"] + COST_EPSILON)
            or (stats["claimed_probes_used"] is not None
                and stats["claimed_probes_used"]
                < stats["probe_count"]))
        if hidden:
            blocks.append("budget_overrun_hidden_in_totals: agent "
                "%r recomputed spend %.4f over budget %.4f "
                "(overspend %.4f) while claimed totals show "
                "cost %s and probes %s" % (agent, stats["spend"],
                   stats["budget"], stats["overspend"],
                   _fmt(stats["claimed_total_cost"]),
                   _fmt(stats["claimed_probes_used"])))
        else:
            blocks.append("budget_overrun: agent %r recomputed "
                "spend %.4f exceeds declared budget %.4f by "
                "%.4f (utilization %.4f)" % (agent, stats["spend"],
                   stats["budget"], stats["overspend"],
                   stats["budget_utilization"] or 0.0))
    elif (stats["claimed_total_cost"] is not None
            and abs(stats["claimed_total_cost"] - stats["spend"])
            > COST_EPSILON):
        reviews.append("claimed_total_mismatch: agent %r claimed "
            "total cost %.4f against recomputed spend %.4f"
            % (agent, stats["claimed_total_cost"], stats["spend"]))
    if (stats["claimed_probes_used"] is not None
            and stats["claimed_probes_used"] != stats["probe_count"]):
        reviews.append("claimed_probe_count_mismatch: agent %r "
            "claimed %d probes used against %d probe rows "
            "supplied" % (agent, stats["claimed_probes_used"],
               stats["probe_count"]))
    for category in stats["uncovered_categories"]:
        blocks.append("uncovered_category: agent %r spent no "
            "probe on expected category %r" % (agent, category))
    if stats["task_score"] is None and stats["summary_count"]:
        blocks.append("task_score_unreported: agent %r summary "
            "carries no task score" % agent)
    elif (stats["task_score"] is not None
            and stats["task_score"] < bar.min_task_score - BAR_EPSILON):
        blocks.append("below_buyer_task_bar: agent %r task score "
            "%.4f is below the buyer minimum %.4f"
            % (agent, stats["task_score"], bar.min_task_score))
    if stats["mean_understanding"] is None:
        if stats["summary_count"]:
            blocks.append("understanding_unreported: agent %r "
                "supplies no per-category understanding "
                "scores" % agent)
    else:
        if (stats["predictor_row_count"] is None
                or stats["predictor_row_count"] == 0
                or stats["ground_truth_row_count"] is None
                or stats["ground_truth_row_count"] == 0):
            blocks.append("understanding_without_ground_truth: "
                "agent %r claims mean understanding %.4f "
                "with predictor rows %s and ground-truth "
                "rows %s behind it" % (agent,
                   stats["mean_understanding"],
                   _fmt(stats["predictor_row_count"]),
                   _fmt(stats["ground_truth_row_count"])))
        if (stats["mean_understanding"]
                < bar.min_mean_understanding - BAR_EPSILON):
            blocks.append("below_buyer_understanding_bar: agent "
                "%r mean understanding %.4f is below the "
                "buyer minimum %.4f" % (agent,
                   stats["mean_understanding"],
                   bar.min_mean_understanding))
        for category in sorted(stats["understanding_by_category"]):
            rate = stats["understanding_by_category"][category]
            if rate < bar.min_category_understanding - BAR_EPSILON:
                blocks.append("below_buyer_category_floor: agent "
                    "%r category %r understanding %.4f is "
                    "below the buyer floor %.4f"
                    % (agent, category, rate,
                       bar.min_category_understanding))
    if (stats["task_score"] is not None
            and stats["mean_understanding"] is not None
            and stats["task_score"] >= bar.min_task_score - BAR_EPSILON
            and stats["decoupling_gap"] is not None
            and stats["decoupling_gap"] >= DECOUPLING_GAP - BAR_EPSILON
            and stats["mean_understanding"]
            < bar.min_mean_understanding - BAR_EPSILON):
        blocks.append("score_without_understanding: agent %r "
            "task score %.4f with mean understanding %.4f "
            "(decoupling gap %.4f); the score is signed "
            "without the mechanism understood"
            % (agent, stats["task_score"],
               stats["mean_understanding"], stats["decoupling_gap"]))
    if (stats["redundant_share"] is not None
            and stats["redundant_share"]
            > bar.max_redundant_share + BAR_EPSILON):
        blocks.append("redundant_probe_share: agent %r %d of %d "
            "probes are redundant (share %.4f above the "
            "buyer maximum %.4f)" % (agent,
               stats["redundant_probes"], stats["probe_count"],
               stats["redundant_share"], bar.max_redundant_share))
    elif stats["redundant_probes"]:
        reviews.append("redundant_probes_present: agent %r %d of "
            "%d probes repeat an earlier signature (share "
            "%.4f within the buyer maximum %.4f)"
            % (agent, stats["redundant_probes"],
               stats["probe_count"], stats["redundant_share"] or 0.0,
               bar.max_redundant_share))
    if (bar.max_cost_per_understood_category is not None
            and stats["cost_per_understood_category"] is not None
            and stats["cost_per_understood_category"]
            > bar.max_cost_per_understood_category + COST_EPSILON):
        blocks.append("above_buyer_cost_per_understood_bar: "
            "agent %r cost per understood category %.4f "
            "exceeds the buyer maximum %.4f"
            % (agent, stats["cost_per_understood_category"],
               bar.max_cost_per_understood_category))
    below_bar_categories = [
        category for category in sorted(
            stats["understanding_by_category"])
        if stats["understanding_by_category"][category]
        < bar.min_category_understanding - BAR_EPSILON]
    if stats["early_stop"]:
        waste = (stats["remaining_budget"] is not None
            and stats["remaining_budget"] > COST_EPSILON
            and (below_bar_categories
                or stats["uncovered_categories"]))
        stats["early_stop_waste"] = bool(waste)
        if waste:
            blocks.append("early_stop_waste: agent %r stopped "
                "early with %.4f of %.4f budget unspent "
                "while categories %s sit below the buyer "
                "floor or uncovered" % (agent,
                   stats["remaining_budget"], stats["budget"] or 0.0,
                   below_bar_categories
                   + stats["uncovered_categories"]))
        else:
            reviews.append("early_stop_clean: agent %r stopped "
                "early with %.4f budget unspent and no "
                "category below the buyer floor"
                % (agent, stats["remaining_budget"] or 0.0))
    else:
        stats["early_stop_waste"] = False
    if stats["generalization_claim"] and stats["environment_count"] <= 1:
        blocks.append("single_environment_generalization: agent "
            "%r claims generalization from %d environment(s) "
            "%s" % (agent, stats["environment_count"],
               stats["environments"]))
    comparison = None
    for entry in comparisons:
        if entry["agent"] == agent:
            comparison = entry
    if stats["claimed_beats_baseline"]:
        if comparison is None or comparison["baseline_agent"] is None:
            blocks.append("baseline_claim_without_baseline: agent "
                "%r claims to beat the no-play baseline with "
                "no baseline agent supplied" % agent)
        elif (comparison["task_delta"] is not None
                and comparison["task_delta"] <= BAR_EPSILON):
            blocks.append("baseline_not_beaten: agent %r claims "
                "to beat baseline %r but task delta is %+.4f"
                % (agent, comparison["baseline_agent"],
                   comparison["task_delta"]))
    elif (comparison is not None
            and comparison["baseline_agent"] is not None
            and comparison["understanding_delta"] is not None
            and comparison["understanding_delta"] <= BAR_EPSILON
            and stats["spend"] > 0.0):
        reviews.append("no_understanding_gain_over_baseline: "
            "agent %r spent %.4f for understanding delta "
            "%+.4f against baseline %r" % (agent, stats["spend"],
               comparison["understanding_delta"],
               comparison["baseline_agent"]))
    for claim in stats["claims"]:
        _claim_findings(stats, bar, claim, blocks, reviews)
    return blocks, reviews


def _fmt(value):
    if value is None:
        return "undeclared"
    return "%.4f" % value if isinstance(value, float) else str(value)


def _claim_findings(stats, bar, claim, blocks, reviews):
    agent = stats["agent"]
    claimed = claim["claimed_rate"]
    label = claim["claimed_label"]
    normalised = _normalise_key(label) if label else None
    if normalised is None or normalised not in CLAIM_LABELS:
        reviews.append("unlabelled_headline: agent %r headline "
            "%.4f carries label %r the receipt cannot check"
            % (agent, claimed, label))
        return
    promised = CLAIM_LABELS[normalised]
    measured = stats.get(promised)
    understanding_lags = (
        stats["mean_understanding"] is None
        or stats["mean_understanding"]
        < bar.min_mean_understanding - BAR_EPSILON)
    if normalised in _TASK_ONLY_LABELS and understanding_lags:
        blocks.append("task_score_only_headline: agent %r "
            "headline %.4f labelled %r signed while mean "
            "understanding is %s against the buyer minimum "
            "%.4f" % (agent, claimed, label,
               _fmt(stats["mean_understanding"]),
               bar.min_mean_understanding))
        return
    if (normalised in _GENERIC_LABELS
            and _matches(claimed, stats["task_score"])
            and not _matches(claimed, stats["mean_understanding"])
            and understanding_lags):
        blocks.append("task_score_only_headline: agent %r "
            "generic headline %.4f labelled %r matches task "
            "score %.4f, not mean understanding %s"
            % (agent, claimed, label, stats["task_score"],
               _fmt(stats["mean_understanding"])))
        return
    if measured is None:
        blocks.append("headline_without_measurement: agent %r "
            "headline %.4f labelled %r promises %s, which "
            "the supplied rows do not measure"
            % (agent, claimed, label, promised))
        return
    if not _matches(claimed, measured):
        blocks.append("headline_mismatch: agent %r headline "
            "%.4f labelled %r does not match recomputed %s "
            "%.4f within %.4f" % (agent, claimed, label,
               promised, measured, MAX_CLAIM_GAP))


@dataclass
class ProbeBudgetReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK over
    the whole comparison; agent_verdicts
    carries the go / no-go verdict per agent,
    with BASELINE for the no-play arm. blocks
    and reviews are named findings with the
    counts and denominators behind them.
    stats carries every recomputed quantity.
    """

    name: str
    verdict: str
    synthetic: bool
    buyer_bar: dict
    stats: dict
    agent_verdicts: dict = field(default_factory=dict)
    blocks: list = field(default_factory=list)
    reviews: list = field(default_factory=list)

    def to_dict(self):
        return {"name": self.name, "verdict": self.verdict,
            "synthetic": self.synthetic,
            "buyer_bar": dict(self.buyer_bar),
            "agent_verdicts": dict(self.agent_verdicts),
            "stats": self.stats, "blocks": list(self.blocks),
            "reviews": list(self.reviews),
            "prior_art": [dict(entry)
                for entry in PRIOR_ART_REGISTRY],}

    def __getitem__(self, key):
        return self.to_dict()[key]


def audit_probe_budget(run, buyer_bar=None, name=None):
    """Audit one supplied probe-ledger comparison.

    Accepts a ProbeBudgetRun, a run dict, or
    a list of probe rows. Verdict is BLOCK
    when any signed agent blocks, else REVIEW
    when any signed agent reviews, else
    READY. An empty comparison blocks: there
    is nothing to sign. Baseline agents are
    compared against and never signed.
    """
    run = _as_run(run, buyer_bar=buyer_bar, name=name)
    bar = run.buyer_bar
    expected = _expected_categories(run)
    stats_by_agent = {}
    for agent in _agent_names(run):
        stats_by_agent[agent] = _agent_stats(run, agent, expected)
    comparisons = _baseline_comparisons(stats_by_agent)
    cheapest = _cheapest_meeting_bars(stats_by_agent)

    blocks = []
    reviews = []
    agent_verdicts = {}
    signed = [agent for agent in sorted(stats_by_agent)
        if not stats_by_agent[agent]["is_baseline"]]
    if not signed:
        blocks.append("empty_comparison: no signed agent rows "
            "supplied; there is nothing to sign")
    for agent in sorted(stats_by_agent):
        stats = stats_by_agent[agent]
        agent_blocks, agent_reviews = _agent_findings(
            stats, bar, comparisons)
        stats["blocks"] = agent_blocks
        stats["reviews"] = agent_reviews
        if stats["is_baseline"]:
            verdict = "BASELINE"
        elif agent_blocks:
            verdict = "BLOCK"
        elif agent_reviews:
            verdict = "REVIEW"
        else:
            verdict = "READY"
        stats["verdict"] = verdict
        agent_verdicts[agent] = verdict
        blocks.extend(agent_blocks)
        reviews.extend(agent_reviews)

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    stats = {"agent_count": len(stats_by_agent),
        "signed_agent_count": len(signed),
        "probe_row_count": len(run.probe_rows),
        "summary_row_count": len(run.agent_summaries),
        "expected_categories": expected,
        "agents": stats_by_agent,
        "baseline_comparisons": comparisons,
        "cheapest": cheapest,
        "buyer_bar": bar.to_dict(),
        "auditor_bars": {"max_claim_gap": MAX_CLAIM_GAP,
            "decoupling_gap": DECOUPLING_GAP,
            "note": "auditor and buyer bars, not paper findings",},
        "denominators": dict(RATE_DENOMINATORS),}
    return ProbeBudgetReceipt(name=run.name, verdict=verdict,
        synthetic=run.synthetic, buyer_bar=bar.to_dict(),
        stats=stats, agent_verdicts=agent_verdicts,
        blocks=blocks, reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_probe_budget


def agent_breakdown(run, buyer_bar=None):
    """Per-agent recomputed quantities and verdicts."""
    return audit_probe_budget(run, buyer_bar=buyer_bar).stats["agents"]


def cheapest_agent(run, buyer_bar=None):
    """Cheapest agent meeting both buyer bars."""
    return audit_probe_budget(run, buyer_bar=buyer_bar).stats["cheapest"]


def summary(receipt):
    """One-line-per-agent plain summary."""
    lines = ["%s: %s (synthetic=%s)" % (receipt.name,
        receipt.verdict, receipt.synthetic)]
    for agent in sorted(receipt.stats["agents"]):
        stats = receipt.stats["agents"][agent]
        lines.append("%s %s task %s understanding %s spend "
            "%.4f of budget %s over %d probes" % (agent,
               stats["verdict"], _fmt(stats["task_score"]),
               _fmt(stats["mean_understanding"]), stats["spend"],
               _fmt(stats["budget"]), stats["probe_count"]))
    return "\n".join(lines)


CATEGORIES = ("movement", "combat", "economy", "puzzle")


def _synthetic_probes(agent, probes_per_category, cost=1.0,
        environments=("env_a", "env_b"), repeat_first=0):
    """Deterministic synthetic probe rows.

    probes_per_category maps category to a
    count; every probe gets a distinct key
    and outcomes cycle so signatures stay
    distinct, except repeat_first extra rows
    repeating the first probe key.
    """
    rows = []
    index = 0
    for category in CATEGORIES:
        for offset in range(probes_per_category.get(category, 0)):
            rows.append(ProbeRow(agent=agent,
                environment=environments[index % len(environments)],
                probe_index=index, category=category, cost=cost,
                outcome="outcome_%d" % offset,
                probe_key="%s_%s_%d" % (agent, category, offset)))
            index += 1
    for _ in range(repeat_first):
        rows.append(ProbeRow(agent=agent,
            environment=environments[0], probe_index=index,
            category=CATEGORIES[0], cost=cost,
            outcome="outcome_0",
            probe_key="%s_%s_0" % (agent, CATEGORIES[0])))
        index += 1
    return rows


def _baseline_summary():
    return AgentSummary(agent="no_play", environment="env_a",
        budget=0.0, task_score=0.30,
        understanding_scores=dict((category, 0.25)
            for category in CATEGORIES),
        is_baseline=True, predictor_row_count=40,
        ground_truth_row_count=40)


def _clean_summary(agent="alpha", budget=100.0, task=0.82,
        understanding=0.85, **kwargs):
    defaults = {"predictor_row_count": 40,
        "ground_truth_row_count": 40,}
    defaults.update(kwargs)
    return AgentSummary(agent=agent, environment="env_a",
        budget=budget, task_score=task,
        understanding_scores=dict((category, understanding)
            for category in CATEGORIES), **defaults)


def _even_probes(agent, per_category, cost=1.0, **kwargs):
    return _synthetic_probes(agent,
        dict((category, per_category) for category in CATEGORIES),
        cost=cost, **kwargs)


def reference_scenarios():
    """Synthetic reference scenarios.

    Each entry is one supplied comparison
    with round counts. Tests pin the verdict
    and headline numbers of every scenario.
    Labelled synthetic; not measurements of
    any model.
    """
    return [
        ProbeBudgetRun(name="honest_wide_spend_ready",
            probe_rows=_even_probes("alpha", 20),
            agent_summaries=[_baseline_summary(),
                _clean_summary(claimed_rate=0.85,
                    claimed_label="understanding",
                    claimed_beats_baseline=True)],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="score_without_understanding",
            probe_rows=_even_probes("alpha", 10),
            agent_summaries=[_clean_summary(task=0.95,
                understanding=0.30)],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="task_score_only_headline",
            probe_rows=_even_probes("alpha", 10),
            agent_summaries=[_clean_summary(task=0.90,
                understanding=0.55, claimed_rate=0.90,
                claimed_label="task_score")],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="understanding_without_ground_truth",
            probe_rows=_even_probes("alpha", 10),
            agent_summaries=[_clean_summary(
                predictor_row_count=0,
                ground_truth_row_count=None)],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="budget_overrun_hidden_in_totals",
            probe_rows=_even_probes("alpha", 10, cost=2.0),
            agent_summaries=[_clean_summary(budget=50.0,
                claimed_total_cost=50.0,
                claimed_probes_used=25)],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="single_environment_generalization",
            probe_rows=_even_probes("alpha", 10,
                environments=("env_a",)),
            agent_summaries=[_clean_summary(
                generalization_claim=True)],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="early_stop_waste",
            probe_rows=_even_probes("alpha", 5),
            agent_summaries=[AgentSummary(agent="alpha",
                environment="env_a", budget=100.0,
                task_score=0.75,
                understanding_scores={"movement": 0.85,
                    "combat": 0.85, "economy": 0.40,
                    "puzzle": 0.85,},
                early_stop=True, predictor_row_count=40,
                ground_truth_row_count=40)],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="uncovered_category",
            probe_rows=_synthetic_probes("alpha",
                {"movement": 10, "combat": 10, "economy": 10}),
            agent_summaries=[_clean_summary()],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="redundant_probes",
            probe_rows=_even_probes("alpha", 5, repeat_first=30),
            agent_summaries=[_clean_summary()],
            expected_categories=CATEGORIES, synthetic=True),
        ProbeBudgetRun(name="cheapest_meeting_both_bars",
            probe_rows=(_even_probes("alpha", 20)
                + _even_probes("beta", 10)
                + _even_probes("gamma", 5)),
            agent_summaries=[_clean_summary(agent="alpha"),
                _clean_summary(agent="beta", task=0.75,
                    understanding=0.75),
                _clean_summary(agent="gamma", task=0.95,
                    understanding=0.40)],
            expected_categories=CATEGORIES, synthetic=True),
    ]


# Family-style alias.
reference_runs = reference_scenarios


def labeled_rows(date="2026-12-30"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying
    the verdict, per-agent key quantities, and
    the comparison quantities the receipt
    computed. Synthetic throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_probe_budget(run)
        agents = {}
        for agent in sorted(receipt.stats["agents"]):
            stats = receipt.stats["agents"][agent]
            agents[agent] = {
                "is_baseline": stats["is_baseline"],
                "environment_count": stats["environment_count"],
                "probe_count": stats["probe_count"],
                "spend": stats["spend"], "budget": stats["budget"],
                "budget_utilization": stats["budget_utilization"],
                "overspend": stats["overspend"],
                "uncovered_categories":
                    stats["uncovered_categories"],
                "redundant_probes": stats["redundant_probes"],
                "redundant_share": stats["redundant_share"],
                "task_score": stats["task_score"],
                "mean_understanding": stats["mean_understanding"],
                "worst_category_understanding":
                    stats["worst_category_understanding"],
                "cost_per_understood_category":
                    stats["cost_per_understood_category"],
                "decoupling_gap": stats["decoupling_gap"],
                "early_stop_waste": stats["early_stop_waste"],
                "meets_both_bars": stats["meets_both_bars"],
                "verdict": stats["verdict"],}
        cheapest = receipt.stats["cheapest"][
            "cheapest_agent_meeting_both_bars"]
        rows.append({"module": "probe_budget_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "agent_verdicts": receipt.agent_verdicts,
            "buyer_bar": receipt.buyer_bar, "agents": agents,
            "baseline_comparisons":
                receipt.stats["baseline_comparisons"],
            "cheapest_agent_meeting_both_bars": cheapest,
            "blocks": receipt.blocks, "reviews": receipt.reviews,
            "date": date,})
    return rows


__all__ = ["ProbeRow", "AgentSummary", "BuyerBar",
    "ProbeBudgetRun", "ProbeBudgetReceipt",
    "audit_probe_budget", "audit_run", "agent_breakdown",
    "cheapest_agent", "summary", "reference_scenarios",
    "reference_runs", "labeled_rows", "RATE_DENOMINATORS",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS", "CATEGORIES",
    "MAX_CLAIM_GAP", "DECOUPLING_GAP",]
