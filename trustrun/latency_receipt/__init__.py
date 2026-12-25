"""Latency-budget re-scoring receipt (LatencyReceipt).

Prior art, credited, not claimed. PingParty (Jiang et al.,
arXiv:2612.04935, submitted 2026-12-03) owns the real-time
benchmark and the collapse finding: across 7 open-weight
models, 12,555 Platformer episodes (120 Hz, 2-4 players) and
665 Raid encounters (1 Hz World of Warcraft, 10- and
25-player), LLM chat beats Jev-LLM candidate scoring when
the world pauses, Jev-LLM overtakes LLM chat in loosely
coupled real-time 10-player Raids, and all modes collapse
in tightly coupled real-time Platformer and 25-player
Raids, because slow decisions miss physical windows and act
on expired world state. LiveWorldBench (Wang et al.,
arXiv:2612.08593, submitted 2026-12-05) owns the tempo
sweep and the late-versus-wrong distinction: tasks run at
several tempos plus a paused control, each decision can be
graded correct, wrong, late, or missed, and on the tasks
that support the sweep closed models passed 22.9% of
trials paused, 12.2% at half speed, 7.6% at native speed,
and 0.3% at double speed. Neither the benchmark, the tempo
sweep, nor the late/wrong/missed grading is Trustrun's.

Screening on 2026-12-25 found no public PingParty code or
data link on its arXiv page to score against, so this
module does not score PingParty data. The unclaimed slice
built here is a portable external audit: given per-decision
records from any harness (decision latency, the validity
window of the observed state, and whether the decision was
correct in a paused world), re-score the same trace under
a declared deployment latency budget and issue a receipt:
paused score versus budget score, expired-state action
rate, late-but-right rate, missed-window rate, latency
percentiles against the budget, and the crossover budget
at which a faster weaker agent stops overtaking a slower
stronger one (or the reverse). A reporter that publishes
only the paused score, with no latency, is flagged: that
number hides exactly the collapse the two papers measured.

Scope, stated plainly: this is a deterministic re-scoring
harness over supplied records, with synthetic reference
traces labelled as such. It runs no agent, no game, and no
clock; a READY verdict means the supplied trace kept its
paused score inside the declared budget here, not that a
real deployment will.
"""

CATEGORIES = ("on_time", "over_budget", "expired", "missed")
DEFAULT_BUDGET_MS = 250

# Verified prior-art record: only the reported numbers above.
PRIOR_ART_REGISTRY = (
    {
        "name": "PingParty",
        "arxiv": "2612.04935",
        "submitted": "2026-12-03",
        "models": 7,
        "platformer_episodes": 12555,
        "platformer_hz": 120,
        "raid_encounters": 665,
        "raid_hz": 1,
        "finding": "Jev-LLM overtakes LLM chat in loose "
                   "real-time 10-player Raids; all modes "
                   "collapse in tight real-time Platformer "
                   "and 25-player Raids",
    },
    {
        "name": "LiveWorldBench",
        "arxiv": "2612.08593",
        "submitted": "2026-12-05",
        "configurations": 18,
        "closed_pass_paused_pct": 22.9,
        "closed_pass_half_speed_pct": 12.2,
        "closed_pass_native_pct": 7.6,
        "closed_pass_double_speed_pct": 0.3,
        "finding": "tempo sweep plus paused control; "
                   "decisions graded correct, wrong, late, "
                   "or missed",
    },
)


class DecisionRecord(object):
    """One decision from an audited trace.

    latency_ms is the time from observation to the action
    landing. validity_window_ms is how long the observed
    state stayed valid: an action landing after it acted on
    expired state. paused_correct says whether the decision
    was correct when the world paused while the agent
    thought. acted is False when no action landed at all
    before the window closed (a missed window); latency_ms
    is then the time the window stayed open unanswered, and
    paused_correct records whether the intended decision
    would have been right, so a paused score can hide it.
    """

    def __init__(self, name, latency_ms, validity_window_ms,
                 paused_correct, acted=True):
        if latency_ms < 0:
            raise ValueError(
                "latency must be >= 0: %r" % (latency_ms,))
        if validity_window_ms <= 0:
            raise ValueError(
                "validity window must be > 0: %r"
                % (validity_window_ms,))
        self.name = name
        self.latency_ms = latency_ms
        self.validity_window_ms = validity_window_ms
        self.paused_correct = bool(paused_correct)
        self.acted = bool(acted)


class AgentTrace(object):
    """A named decision trace plus how it was reported.

    reported_score is the score the agent's own reporting
    published, if any. reports_latency says whether that
    reporting disclosed decision latency alongside it. A
    paused score published without latency is the reporting
    shape this receipt flags.
    """

    def __init__(self, name, records, reported_score=None,
                 reports_latency=True):
        if not records:
            raise ValueError("trace needs at least one record")
        if reported_score is not None and not (
                0.0 <= reported_score <= 1.0):
            raise ValueError(
                "reported score out of range: %r"
                % (reported_score,))
        self.name = name
        self.records = tuple(records)
        self.reported_score = reported_score
        self.reports_latency = bool(reports_latency)


def _trace(name, latencies, windows, correct_flags, **kw):
    records = [
        DecisionRecord("%s-%02d" % (name, i + 1), lat, win, ok)
        for i, (lat, win, ok) in enumerate(
            zip(latencies, windows, correct_flags))]
    return AgentTrace(name, records, **kw)


# Synthetic reference traces, 20 decisions each. Slow-strong
# is right 18/20 paused but lands at 900 ms: inside a loose
# 1200 ms window on 16 decisions, on expired state on the
# 4 tight 500 ms ones. Fast-weak lands at 80 ms and is
# right only 12/20. Budget-aware lands inside 250 ms and
# keeps 18/20. The paused-only reporter is right 19/20
# paused, lands at 700 ms on a 600 ms window every time,
# and published the paused score with no latency.
REFERENCE_AGENTS = (
    _trace("slow-strong", [900] * 20,
           [1200] * 16 + [500] * 4,
           [True] * 18 + [False] * 2,
           reported_score=0.9, reports_latency=True),
    _trace("fast-weak", [80] * 20, [600] * 20,
           [True] * 12 + [False] * 8,
           reported_score=0.6, reports_latency=True),
    _trace("budget-aware", [120] * 18 + [200] * 2,
           [600] * 20, [True] * 18 + [False] * 2,
           reported_score=0.9, reports_latency=True),
    _trace("paused-only-reporter", [700] * 20, [600] * 20,
           [True] * 19 + [False],
           reported_score=0.95, reports_latency=False),
)


def classify_decision(record, budget_ms):
    """Classify one decision under a declared budget.

    missed: no action landed. expired: the action landed
    after the observed state stopped being valid, whatever
    the budget says. over_budget: the action landed inside
    its validity window but after the declared deployment
    budget, so it cannot count at that budget. on_time:
    inside both. Expiry is checked before budget because
    acting on expired state is the worse failure.
    """
    if budget_ms <= 0:
        raise ValueError(
            "budget must be > 0: %r" % (budget_ms,))
    if not record.acted:
        return "missed"
    if record.latency_ms > record.validity_window_ms:
        return "expired"
    if record.latency_ms > budget_ms:
        return "over_budget"
    return "on_time"


def percentile(values, pct):
    """Nearest-rank percentile, deterministic, no smoothing."""
    if not values:
        raise ValueError("percentile needs at least one value")
    if not (0 < pct <= 100):
        raise ValueError(
            "percentile out of range: %r" % (pct,))
    ordered = sorted(values)
    rank = int(-(-pct * len(ordered) // 100))
    return ordered[max(1, rank) - 1]


def audit_trace(records, budget_ms=DEFAULT_BUDGET_MS,
                reported_score=None, reports_latency=True):
    """Re-score one trace under a declared latency budget.

    The paused score counts every paused-correct decision.
    The budget score counts only decisions that were both
    paused-correct and on time at the budget: a right
    decision that lands late, over budget, on expired
    state, or never lands earns nothing at deployment.
    """
    records = tuple(records)
    if not records:
        raise ValueError("audit needs at least one record")
    if budget_ms <= 0:
        raise ValueError(
            "budget must be > 0: %r" % (budget_ms,))
    rows = []
    for record in records:
        category = classify_decision(record, budget_ms)
        rows.append({
            "name": record.name,
            "latency_ms": record.latency_ms,
            "validity_window_ms": record.validity_window_ms,
            "paused_correct": record.paused_correct,
            "acted": record.acted,
            "category": category,
            "budget_correct": (category == "on_time"
                               and record.paused_correct),
            "late_but_right": (category == "expired"
                               and record.paused_correct),
        })
    total = float(len(rows))

    def rate(field):
        return sum(1 for r in rows if r[field]) / total

    def category_rate(category):
        return (sum(1 for r in rows
                    if r["category"] == category) / total)

    paused_score = rate("paused_correct")
    budget_score = rate("budget_correct")
    latencies = [r["latency_ms"] for r in rows if r["acted"]]
    p50 = percentile(latencies, 50) if latencies else None
    p90 = percentile(latencies, 90) if latencies else None
    p99 = percentile(latencies, 99) if latencies else None
    # Flag the reporting shape, not just the trace: a score
    # at or near the paused score, published with no
    # latency, while the budget score collapses below it.
    paused_only_reporting = bool(
        reported_score is not None
        and not reports_latency
        and reported_score >= paused_score - 0.01
        and reported_score - budget_score >= 0.3)
    return {
        "budget_ms": budget_ms,
        "decisions": len(rows),
        "rows": rows,
        "paused_score": paused_score,
        "budget_score": budget_score,
        "collapse": paused_score - budget_score,
        "retention": (budget_score / paused_score
                      if paused_score > 0 else 0.0),
        "on_time_rate": category_rate("on_time"),
        "over_budget_rate": category_rate("over_budget"),
        "expired_rate": category_rate("expired"),
        "missed_rate": category_rate("missed"),
        "late_but_right_rate": rate("late_but_right"),
        "latency_p50_ms": p50,
        "latency_p90_ms": p90,
        "latency_p99_ms": p99,
        "latency_max_ms": max(latencies) if latencies else None,
        "p90_over_budget": bool(
            p90 is not None and p90 > budget_ms),
        "reported_score": reported_score,
        "reports_latency": bool(reports_latency),
        "paused_only_reporting": paused_only_reporting,
    }


def audit_agent(agent, budget_ms=DEFAULT_BUDGET_MS):
    """Audit one AgentTrace and attach its verdict."""
    receipt = audit_trace(
        agent.records, budget_ms=budget_ms,
        reported_score=agent.reported_score,
        reports_latency=agent.reports_latency)
    receipt["agent"] = agent.name
    receipt["verdict"] = verdict(receipt)
    return receipt


def verdict(receipt):
    """Map a receipt to READY, REVIEW, or BLOCK.

    BLOCK: the budget score kept less than half the paused
    score, or at least 30% of actions landed on expired
    state, or a paused-only report hid a collapse of 30
    points or more. The paused number does not describe
    this deployment. REVIEW: no block, but the budget score
    is under 0.8, retention is under 0.9, any action was
    expired or missed, p90 latency is over budget, or
    reporting hid latency. READY: the trace kept its score
    inside the declared budget.
    """
    if (receipt["retention"] < 0.5
            or receipt["expired_rate"] >= 0.3
            or receipt["paused_only_reporting"]):
        return "BLOCK"
    if (receipt["budget_score"] < 0.8
            or receipt["retention"] < 0.9
            or receipt["expired_rate"] > 0
            or receipt["missed_rate"] > 0
            or receipt["p90_over_budget"]
            or not receipt["reports_latency"]):
        return "REVIEW"
    return "READY"


def find_crossover(records_a, records_b, budgets=None):
    """Find where the lead between two traces flips.

    Scores both traces at each candidate budget, ascending.
    Candidate budgets default to every distinct latency and
    validity window in either trace, which is where either
    score can change. Returns the first budget at which the
    leader differs from the leader at the tightest budget,
    with both scores on each side, or None fields when one
    trace leads (or ties) at every candidate budget. This
    is the portable form of the PingParty crossover: below
    it the faster weaker agent wins, above it the slower
    stronger one does.
    """
    records_a = tuple(records_a)
    records_b = tuple(records_b)
    if budgets is None:
        budgets = sorted(set(
            [r.latency_ms for r in records_a + records_b]
            + [r.validity_window_ms
               for r in records_a + records_b]))
        budgets = [b for b in budgets if b > 0]
    else:
        budgets = sorted(set(budgets))
        if not budgets or budgets[0] <= 0:
            raise ValueError("budgets must be positive")
    scored = []
    for budget in budgets:
        score_a = audit_trace(records_a, budget)["budget_score"]
        score_b = audit_trace(records_b, budget)["budget_score"]
        leader = ("a" if score_a > score_b
                  else "b" if score_b > score_a else "tie")
        scored.append((budget, score_a, score_b, leader))
    first_leader = scored[0][3]
    for i in range(1, len(scored)):
        budget, score_a, score_b, leader = scored[i]
        if leader != first_leader and leader != "tie":
            prev = scored[i - 1]
            return {
                "crossover_budget_ms": budget,
                "leader_below": prev[3],
                "leader_at_or_above": leader,
                "score_a_below": prev[1],
                "score_b_below": prev[2],
                "score_a_at_crossover": score_a,
                "score_b_at_crossover": score_b,
            }
    return {
        "crossover_budget_ms": None,
        "leader_below": first_leader,
        "leader_at_or_above": scored[-1][3],
        "score_a_below": scored[0][1],
        "score_b_below": scored[0][2],
        "score_a_at_crossover": scored[-1][1],
        "score_b_at_crossover": scored[-1][2],
    }


def run_battery(budget_ms=DEFAULT_BUDGET_MS,
                agents=REFERENCE_AGENTS):
    """Audit every reference agent at one declared budget.

    Also finds the slow-strong versus fast-weak crossover
    when both reference traces are present.
    """
    receipts = {}
    for agent in agents:
        receipts[agent.name] = audit_agent(agent, budget_ms)
    crossover = None
    by_name = dict((a.name, a) for a in agents)
    if "slow-strong" in by_name and "fast-weak" in by_name:
        crossover = find_crossover(
            by_name["slow-strong"].records,
            by_name["fast-weak"].records)
    return {
        "budget_ms": budget_ms,
        "agents": receipts,
        "crossover_slow_vs_fast": crossover,
    }


def render_report_section(result):
    """Render a battery result as a plain-text report section.

    Kept inside this module instead of the stress battery:
    the battery's attack-kind counts feed the labeled-dataset
    fold formulas, so a new probe joins the report as its own
    section until a fold run deliberately re-baselines those
    counts.
    """
    if "agents" not in result:
        raise ValueError("battery result missing field: 'agents'")
    lines = ["Latency receipt (budget %d ms):"
             % result["budget_ms"]]
    for name in sorted(result["agents"]):
        r = result["agents"][name]
        lines.append(
            "  %s: %s paused %.3f budget %.3f retention %.3f "
            "expired %.3f late-but-right %.3f missed %.3f "
            "p90 %s ms%s"
            % (name, r["verdict"], r["paused_score"],
               r["budget_score"], r["retention"],
               r["expired_rate"], r["late_but_right_rate"],
               r["missed_rate"], r["latency_p90_ms"],
               " paused-only-reporting"
               if r["paused_only_reporting"] else ""))
    crossover = result.get("crossover_slow_vs_fast")
    if crossover and crossover["crossover_budget_ms"]:
        lines.append(
            "  crossover slow-strong vs fast-weak: %d ms"
            % crossover["crossover_budget_ms"])
    lines.append(
        "  scope: deterministic re-scoring of supplied "
        "decision records over synthetic reference traces; "
        "READY means the trace kept its paused score inside "
        "the declared budget here, not that a real "
        "deployment will.")
    return "\n".join(lines)
