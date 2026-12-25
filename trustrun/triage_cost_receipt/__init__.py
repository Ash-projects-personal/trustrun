"""Cross-stack triage cost-per-correct receipt (TriageCostReceipt).

Prior art, credited, not claimed. Parseable's TTRC-Bench
(blog and whitepaper "Telemetry for Agentic Consumers",
2026-12-04/05, vendor-run by Parseable) sent the same 24
hours of synthetic telemetry to Grafana LGTM, ClickHouse,
and Parseable and asked the same 30 incident questions five
times each with two Claude models. Accuracy was 96.7% to
100% on every stack, but a correct answer cost 2.7x as much
on Grafana LGTM as on ClickHouse and 3.8x to 4.3x as much
as on Parseable. On the checkout incident, Grafana LGTM
averaged 6.6 tool calls, 196,000 input tokens, and $0.42
per attempt; ClickHouse 3.2 calls, 62,000 tokens, $0.14;
Parseable 3.0 calls, 25,000 tokens, $0.06. The Grafana vs
ClickHouse comparison was planned before running; the two
Parseable comparisons were exploratory. Those facts were
re-verified against the Parseable write-up on 2026-12-25.

ITBench-AA (Artificial Analysis with IBM, 2026-05-27) owns
the accuracy side on real SRE incidents: 59 tasks (40
public, 19 held out), frontier models below 50%, cost per
task from $0.14 (Gemma 4 31B, 37%) to $5.38 (Claude Opus
4.7, 47%). It prices models on one harness, not the same
agent across observability stacks.

Neither gives an independent receipt that joins the two:
same agent, same incidents, different stacks, cost divided
by correct answers with failed attempts kept in the spend,
plus the honesty flags that decide whether the table can
be trusted (vendor-run, exploratory comparison, accuracy
not matched, cheapest stack also the wrongest). That
receipt is the slice built here.

Scope, stated plainly: a deterministic audit over supplied
attempt records. It runs no agent, contacts no stack, and
prices nothing itself; costs are supplied per attempt. A
READY verdict means the supplied comparison is independent,
pre-registered, and accuracy-matched, not that any stack
is cheaper in production.
"""

STACK_DESIGNS = ("split", "single-store", "other")
# Accuracy spread above this means the stacks were not
# answering equally well, so a cost ratio alone misleads.
ACCURACY_MATCH_MAX_SPREAD = 0.05
# Cost-per-correct spread at or above this is material:
# the buyer pays multiples for the same correct answer.
COST_SPREAD_MATERIAL = 2.0

PRIOR_ART_REGISTRY = (
    {
        "name": "Parseable TTRC-Bench",
        "published": "2026-12-04/05",
        "vendor_run": True,
        "questions": 30,
        "repeats_per_question": 5,
        "accuracy_range": (0.967, 1.0),
        "cost_per_correct_ratios": {
            "grafana_lgtm_vs_clickhouse": 2.7,
            "grafana_lgtm_vs_parseable": (3.8, 4.3),
        },
        "checkout_incident_means": {
            "grafana_lgtm": {"tool_calls": 6.6,
                             "input_tokens": 196000,
                             "cost_usd": 0.42},
            "clickhouse": {"tool_calls": 3.2,
                           "input_tokens": 62000,
                           "cost_usd": 0.14},
            "parseable": {"tool_calls": 3.0,
                          "input_tokens": 25000,
                          "cost_usd": 0.06},
        },
        "preregistered": "grafana_lgtm_vs_clickhouse only; "
                         "parseable comparisons exploratory",
        "finding": "same agent and incidents, accuracy "
                   "96.7-100% on every stack, correct "
                   "answer cost 2.7x on Grafana LGTM vs "
                   "ClickHouse and 3.8-4.3x vs Parseable",
    },
    {
        "name": "ITBench-AA",
        "published": "2026-05-27",
        "tasks": 59,
        "public_tasks": 40,
        "finding": "frontier models below 50% on SRE "
                   "incidents; cost per task $0.14 at 37% "
                   "to $5.38 at 47%, priced per model on "
                   "one harness, not per stack",
    },
)


class AttemptRecord(object):
    """One triage attempt on one stack, as supplied."""

    def __init__(self, record_id, incident_id, correct,
                 cost_usd, input_tokens=0, tool_calls=0,
                 rounds=0, wall_seconds=0.0):
        if cost_usd < 0:
            raise ValueError("cost_usd must be >= 0")
        if input_tokens < 0 or tool_calls < 0 or rounds < 0:
            raise ValueError("counts must be >= 0")
        if wall_seconds < 0:
            raise ValueError("wall_seconds must be >= 0")
        self.record_id = record_id
        self.incident_id = incident_id
        self.correct = bool(correct)
        self.cost_usd = float(cost_usd)
        self.input_tokens = int(input_tokens)
        self.tool_calls = int(tool_calls)
        self.rounds = int(rounds)
        self.wall_seconds = float(wall_seconds)


class StackRun(object):
    """One stack's attempts under one agent/model."""

    def __init__(self, name, records, design="other",
                 vendor_run=False, preregistered=False):
        if design not in STACK_DESIGNS:
            raise ValueError("design must be one of %r"
                             % (STACK_DESIGNS,))
        if not records:
            raise ValueError("records must be non-empty")
        self.name = name
        self.records = list(records)
        self.design = design
        self.vendor_run = bool(vendor_run)
        self.preregistered = bool(preregistered)


def _rate(numerator, denominator):
    if denominator == 0:
        return None
    return numerator / float(denominator)


def audit_stack(run):
    records = run.records
    correct = sum(1 for r in records if r.correct)
    total_cost = sum(r.cost_usd for r in records)
    total_tokens = sum(r.input_tokens for r in records)
    total_calls = sum(r.tool_calls for r in records)
    flags = []
    if correct == 0:
        # Spend with no correct answer: report the spend,
        # never a cost per correct.
        flags.append("zero_correct")
    return {
        "stack": run.name,
        "design": run.design,
        "vendor_run": run.vendor_run,
        "preregistered": run.preregistered,
        "attempts": len(records),
        "incidents": len(set(r.incident_id
                             for r in records)),
        "correct": correct,
        "accuracy": _rate(correct, len(records)),
        "total_cost_usd": total_cost,
        "cost_per_attempt_usd": _rate(total_cost,
                                      len(records)),
        # Failed attempts stay in the spend: total cost of
        # every attempt divided by correct answers.
        "cost_per_correct_usd": _rate(total_cost, correct),
        "input_tokens_per_correct": _rate(total_tokens,
                                          correct),
        "tool_calls_per_correct": _rate(total_calls,
                                        correct),
        "mean_input_tokens": _rate(total_tokens,
                                   len(records)),
        "mean_tool_calls": _rate(total_calls, len(records)),
        "flags": tuple(flags),
        "synthetic_reference": run in REFERENCE_RUNS,
    }


def compare_stacks(runs):
    """Cross-stack receipt over two or more StackRuns."""
    if len(runs) < 2:
        raise ValueError("need at least two stacks")
    receipts = [audit_stack(r) for r in runs]
    priced = [r for r in receipts
              if r["cost_per_correct_usd"] is not None]
    cheapest = min(priced,
                   key=lambda r: r["cost_per_correct_usd"],
                   default=None)
    priciest = max(priced,
                   key=lambda r: r["cost_per_correct_usd"],
                   default=None)
    spread = None
    if cheapest and cheapest["cost_per_correct_usd"] > 0:
        spread = (priciest["cost_per_correct_usd"]
                  / cheapest["cost_per_correct_usd"])
    accuracies = [r["accuracy"] for r in receipts]
    accuracy_spread = max(accuracies) - min(accuracies)

    flags = []
    if any(r["correct"] == 0 for r in receipts):
        flags.append("zero_correct_stack")
    if all(r["vendor_run"] for r in receipts):
        flags.append("vendor_run_only")
    elif any(r["vendor_run"] for r in receipts):
        flags.append("vendor_run_present")
    if not all(r["preregistered"] for r in receipts):
        flags.append("exploratory_comparison")
    if accuracy_spread > ACCURACY_MATCH_MAX_SPREAD + 1e-9:
        flags.append("accuracy_not_matched")
    if spread is not None and spread >= COST_SPREAD_MATERIAL:
        flags.append("material_cost_spread")
    if cheapest is not None:
        best_accuracy = max(accuracies)
        if (best_accuracy - cheapest["accuracy"]
                > ACCURACY_MATCH_MAX_SPREAD + 1e-9):
            flags.append("cheapest_stack_less_accurate")

    if "zero_correct_stack" in flags:
        verdict = "BLOCK"
    elif ({"vendor_run_only", "vendor_run_present",
            "exploratory_comparison",
            "accuracy_not_matched",
            "cheapest_stack_less_accurate"} & set(flags)):
        verdict = "REVIEW"
    else:
        verdict = "READY"

    ratios = {}
    if cheapest and cheapest["cost_per_correct_usd"] > 0:
        for r in priced:
            ratios[r["stack"]] = (
                r["cost_per_correct_usd"]
                / cheapest["cost_per_correct_usd"])

    return {
        "stacks": receipts,
        "cheapest_stack": (cheapest["stack"]
                           if cheapest else None),
        "priciest_stack": (priciest["stack"]
                           if priciest else None),
        "cost_spread": spread,
        "ratios_vs_cheapest": ratios,
        "accuracy_spread": accuracy_spread,
        "flags": tuple(flags),
        "verdict": verdict,
    }


def rank_by_cost_per_correct(runs=None):
    """Cheapest cost per correct first; zero-correct last."""
    if runs is None:
        runs = REFERENCE_RUNS
    receipts = [audit_stack(r) for r in runs]

    def key(receipt):
        cost = receipt["cost_per_correct_usd"]
        return (cost is None,
                cost if cost is not None else 0.0,
                receipt["stack"])

    return [r["stack"] for r in sorted(receipts, key=key)]


def _pool(prefix, count, correct, cost, tokens, calls):
    return [AttemptRecord(
        "%s-%02d" % (prefix, i), "incident-%02d" % (i % 30),
        i < correct, cost, input_tokens=tokens,
        tool_calls=calls)
        for i in range(count)]


# Reference runs. The first three rebuild the reported
# checkout-incident means (5 repeats, all correct) and are
# labelled vendor-run; they model the reported table, they
# are not a re-run. The last two are synthetic controls.
REFERENCE_RUNS = (
    StackRun("grafana-lgtm-reported",
             _pool("lgtm", 5, 5, 0.42, 196000, 7),
             design="split", vendor_run=True,
             preregistered=True),
    StackRun("clickhouse-reported",
             _pool("ch", 5, 5, 0.14, 62000, 3),
             design="single-store", vendor_run=True,
             preregistered=True),
    StackRun("parseable-reported",
             _pool("parseable", 5, 5, 0.06, 25000, 3),
             design="single-store", vendor_run=True,
             preregistered=False),
    StackRun("independent-stack-a",
             _pool("inda", 40, 38, 0.10, 40000, 4),
             design="single-store", vendor_run=False,
             preregistered=True),
    StackRun("independent-stack-b",
             _pool("indb", 40, 38, 0.12, 48000, 5),
             design="split", vendor_run=False,
             preregistered=True),
)
