"""Work unit audit (WorkUnitAudit).

Prior art, credited, not claimed. Salesforce
introduced the Agentic Work Unit on 2026-02-25
and defines it as one discrete task accomplished
by an AI agent, counted when an agent processes a
prompt, completes a reasoning chain or invokes a
tool. In its third quarter of fiscal 2027,
reported 2026-12-02, Salesforce said it delivered
7.2 billion AWUs in the quarter and 15.2 billion
to date, now including activity from acquired
agents Fin and Qualified, and recast the prior
quarters to 1.8 billion and 4.0 billion. The same
release carried no Agentforce ARR figure, after
Agentforce ARR above USD 1.5 billion was reported
for the prior quarter, so the activity unit
became the headline adoption number while
customers still pay in Flex Credits, conversations
or per-user licences. Secondary analyses of that
release note the cumulative total does not fully
reconcile from the previously reported figures
and the disclosed restatement, leaving a residual
no disclosure explains; that arithmetic is
theirs, not reproduced here. The CFO-side
framing is also prior art: Monetizely's CFO guide
to AI usage-based pricing (2026-09-07) lists
Salesforce at USD 2 per conversation or Flex
Credits at USD 500 per 100,000 credits with one
action costing USD 0.10, Intercom Fin at USD 0.99
per defined outcome, and Devin Agent Compute
Units as compute rather than a completed task,
and argues a usage price should be approved only
when the meter records a verified unit of
business work. FoundrySoft's usage-to-outcome
account reports Microsoft announcing Agent 365
Business Analytics and Cost Management at Ignite
2026-11-17 to 2026-11-20 to connect agent
activity and spend to business outcomes, and
argues finance needs every agent trace connected
to a verified event in a system of record.
Unit-economics writing (cost per completed unit,
success rate, rework cost) is likewise prior art.
None of that is claimed here.

The unclaimed slice built here is the
auditor-side, cross-vendor reconciliation receipt
over a declared vendor unit ledger for one
period: vendor-reported units (activity units,
actions, credits, conversations, resolutions)
reconciled against independently verified
terminal outcomes in a system of record, so a
renewal decision rests on verified outcomes per
billed unit rather than on the vendor's own
activity count. It is not another pricing guide,
vendor analytics dashboard or unit-economics
essay. Units are scored against attempted tasks
and verified outcomes, never against themselves:
a unit count with no verified-outcome denominator
is an activity claim, not a result. Activity,
mixed and unknown unit bases cap at REVIEW,
because a prompt processed or a tool invoked is
not a task finished. Billing for a period with
zero verified outcomes blocks outright, as does
an outcome yield so low that billed units are
mostly motion, a large duplicate-unit share (the
same task counted more than once), and a large
restatement of prior-period units with no
disclosed definition change. Restatements,
acquired-agent units folded into the count, and
definition changes are reported as shares of the
declared total, because growth that was bought
or recast is not growth that was earned in the
period. Reopened outcomes are subtracted in
spirit if not in arithmetic: a resolution that
reopens was billed once and finished zero times,
so a high reopen rate caps at REVIEW, as do high
human-escalation share, cost per verified outcome
above the pre-agent baseline, and a billed-unit
count that does not match the declared-unit
count. Unreported counts are distinct from
reported zeros and cap at REVIEW: silence about
verified outcomes is not a verified outcome. A
reported zero reopen count over N verified
outcomes carries its rule-of-three upper bound
(3/N), so a small ledger cannot sign a strong
zero. A comparison across mismatched ledgers
(different attempted-task denominators or
different unit bases) is flagged invalid and its
deltas withheld, because units on different bases
over different task pools do not divide into each
other.

Scope, stated plainly: a deterministic audit over
supplied per-ledger counts. It meters nothing,
reads no vendor invoice and verifies no outcome
itself; counts are supplied by whoever holds the
ledger and the system of record. Nothing here
claims to reproduce Salesforce's reported counts
or any prior-art number. The reference arms are
deterministic synthetic stub arms with round
counts, labelled synthetic, modelling the shapes
(activity-inflated billing with undisclosed
restatement and acquired units, a mixed meter, an
outcome meter, a clean-looking ledger with
verified outcomes unreported, a silent vendor
billing against zero verified outcomes) so the
receipt logic can be tested. They are not vendor
results and not measurements of any organisation.
"""

# Outcome yield (verified outcomes per declared
# unit) below this share, while units are billed,
# blocks outright: the meter is counting motion,
# not finished work. Auditor bar set here.
YIELD_BLOCK_FLOOR = 0.10
# Outcome yield below this share caps at REVIEW.
# Auditor bar.
YIELD_REVIEW_FLOOR = 0.50
# Duplicate units above this share of declared
# units block outright: the same task was counted
# more than once at scale. Auditor bar.
DUPLICATE_BLOCK_CEILING = 0.10
# Any duplicate units cap at REVIEW.
DUPLICATE_REVIEW_CEILING = 0.0
# Restated prior-period units above this share of
# declared units, with no disclosed definition
# change, block outright. Auditor bar.
RESTATEMENT_BLOCK_CEILING = 0.25
# Acquired-agent units above this share of
# declared units cap at REVIEW: that growth was
# bought, not earned in the period. Auditor bar.
ACQUIRED_REVIEW_CEILING = 0.10
# Reopened outcomes above this share of verified
# outcomes cap at REVIEW. Auditor bar.
REOPEN_REVIEW_CEILING = 0.05
# Human-escalated tasks above this share of
# attempted tasks cap at REVIEW. Auditor bar.
ESCALATION_REVIEW_CEILING = 0.25
# Billed units differing from declared units by
# more than this share of declared units cap at
# REVIEW: the invoice and the headline count do
# not describe the same meter. Auditor bar.
BILLED_GAP_REVIEW_CEILING = 0.02
# Fewer declared units than this cannot sign
# READY: a tiny ledger is a claim about the
# ledger, not about the vendor. Auditor bar.
MIN_UNITS = 1000

UNIT_BASES = ("activity", "outcome", "mixed",
              "unknown")

PRIOR_ART_REGISTRY = (
    {
        "name": "The Agentic Work Unit: Converting "
                "Raw Intelligence into Real Work",
        "author": "Salesforce Newsroom (Patrick "
                  "Stokes and Madhav Thattai)",
        "arxiv": None,
        "submitted": "2026-02-25",
        "finding": "introduces the Agentic Work "
                   "Unit as one discrete task "
                   "accomplished by an AI agent, "
                   "counted when an agent "
                   "processes a prompt, completes "
                   "a reasoning chain or invokes "
                   "a tool; the unit definition is "
                   "theirs",
    },
    {
        "name": "Salesforce Delivers Record Third "
                "Quarter Fiscal 2027 Results",
        "author": "Salesforce investor relations",
        "arxiv": None,
        "submitted": "2026-12-02",
        "finding": "7.2 billion Agentic Work Units "
                   "delivered in the quarter and "
                   "15.2 billion to date, now "
                   "including acquired agents Fin "
                   "and Qualified; prior quarters "
                   "recast to 1.8 billion and 4.0 "
                   "billion; no Agentforce ARR "
                   "figure in the release after "
                   "Agentforce ARR above USD 1.5 "
                   "billion the prior quarter; the "
                   "reported counts are theirs and "
                   "no count here reproduces them",
    },
    {
        "name": "CFO's Guide: How to Effectively "
                "Evaluate AI Usage-Based Pricing "
                "Models?",
        "author": "Monetizely",
        "arxiv": None,
        "submitted": "2026-09-07",
        "finding": "buyer-side pricing evaluation: "
                   "Salesforce USD 2 per "
                   "conversation or Flex Credits "
                   "USD 500 per 100,000 credits "
                   "with one action at USD 0.10, "
                   "Intercom Fin USD 0.99 per "
                   "defined outcome, Devin Agent "
                   "Compute Units as compute "
                   "rather than a completed task; "
                   "argues usage pricing should "
                   "be approved only when the "
                   "meter records a verified unit "
                   "of business work finance can "
                   "forecast; the guide is theirs",
    },
    {
        "name": "From Token Spend to "
                "Usage-to-Outcome Analytics: How "
                "CFOs Are Auditing AI Agent ROI "
                "in Q4",
        "author": "FoundrySoft",
        "arxiv": None,
        "submitted": None,
        "finding": "reports Microsoft announcing "
                   "Agent 365 Business Analytics "
                   "and Cost Management at Ignite "
                   "2026-11-17 to 2026-11-20 to "
                   "connect agent activity and "
                   "spend to business outcomes; "
                   "argues finance cannot judge a "
                   "workflow until every agent "
                   "trace connects to a verified "
                   "event in a system of record; "
                   "the account is theirs",
    },
    {
        "name": "Agentic AI Unit Economics: "
                "Measuring Business Value",
        "author": "GAI Insights",
        "arxiv": None,
        "submitted": None,
        "finding": "unit-economics framing: the "
                   "unit is one completed "
                   "workflow outcome finance "
                   "already counted, true unit "
                   "cost is cost per attempt "
                   "divided by success rate plus "
                   "rework cost on failures, and "
                   "most dashboards show inputs "
                   "and guardrails rather than "
                   "that equation; the framing is "
                   "theirs",
    },
)


class UnitLedger(object):
    """One declared vendor unit ledger, one period.

    attempted_tasks is the whole task pool the
    ledger covers; it is the denominator for
    completion and escalation rates, because a
    vendor claim covers every task handed to the
    agent, not the ones it finished.
    declared_units is the vendor-reported unit
    count for the period and unit_basis says what
    one unit is: "activity" (a prompt, reasoning
    chain, tool call or action), "outcome" (a
    defined terminal result such as a resolution),
    "mixed" (both folded into one count) or
    "unknown" (the vendor does not say).
    duplicate_units counts declared units that
    count the same task more than once.
    restated_prior_units is the signed change a
    recast made to previously reported unit counts
    for earlier periods, announced in this period.
    acquired_units counts declared units produced
    by agents the vendor acquired rather than built
    or sold in the period. The optional counts
    default to None, meaning unreported, which is
    distinct from a reported zero:
    verified_outcomes (terminal outcomes confirmed
    in an independent system of record),
    reopened_outcomes (verified outcomes that later
    reopened or were reversed), escalated_tasks
    (attempted tasks handed to a human),
    billed_units (units actually invoiced),
    total_cost (fully loaded period cost in the
    ledger currency), baseline_cost_per_outcome
    (pre-agent cost of one finished outcome),
    definition_changed (whether the vendor
    disclosed a unit-definition change behind any
    restatement) and owner_named (whether a named
    human owns the renewal decision).
    """

    def __init__(self, name, attempted_tasks,
                 declared_units, unit_basis="unknown",
                 duplicate_units=0,
                 restated_prior_units=0,
                 acquired_units=0,
                 verified_outcomes=None,
                 reopened_outcomes=None,
                 escalated_tasks=None,
                 billed_units=None,
                 total_cost=None,
                 baseline_cost_per_outcome=None,
                 definition_changed=None,
                 owner_named=None,
                 arm="", system="", vendor="",
                 synthetic=False):
        if attempted_tasks <= 0:
            raise ValueError(
                "attempted_tasks must be > 0")
        if declared_units <= 0:
            raise ValueError(
                "declared_units must be > 0")
        if unit_basis not in UNIT_BASES:
            raise ValueError(
                "unit_basis must be one of %r"
                % (UNIT_BASES,))
        counts = {
            "duplicate_units": duplicate_units,
            "acquired_units": acquired_units,
        }
        for label, value in counts.items():
            if value < 0:
                raise ValueError(
                    "%s must be >= 0" % label)
            if value > declared_units:
                raise ValueError(
                    "%s must not exceed "
                    "declared_units" % label)
        optional_counts = {
            "verified_outcomes": verified_outcomes,
            "reopened_outcomes": reopened_outcomes,
            "escalated_tasks": escalated_tasks,
            "billed_units": billed_units,
        }
        for label, value in optional_counts.items():
            if value is not None and value < 0:
                raise ValueError(
                    "%s must be >= 0" % label)
        if (verified_outcomes is not None
                and verified_outcomes
                > attempted_tasks):
            raise ValueError(
                "verified_outcomes must not exceed "
                "attempted_tasks")
        if (reopened_outcomes is not None
                and verified_outcomes is not None
                and reopened_outcomes
                > verified_outcomes):
            raise ValueError(
                "reopened_outcomes must not exceed "
                "verified_outcomes")
        if (escalated_tasks is not None
                and escalated_tasks
                > attempted_tasks):
            raise ValueError(
                "escalated_tasks must not exceed "
                "attempted_tasks")
        for label, value in (
                ("total_cost", total_cost),
                ("baseline_cost_per_outcome",
                 baseline_cost_per_outcome)):
            if value is not None and value < 0:
                raise ValueError(
                    "%s must be >= 0" % label)
        self.name = name
        self.attempted_tasks = int(attempted_tasks)
        self.declared_units = int(declared_units)
        self.unit_basis = unit_basis
        self.duplicate_units = int(duplicate_units)
        self.restated_prior_units = int(
            restated_prior_units)
        self.acquired_units = int(acquired_units)
        self.verified_outcomes = (
            None if verified_outcomes is None
            else int(verified_outcomes))
        self.reopened_outcomes = (
            None if reopened_outcomes is None
            else int(reopened_outcomes))
        self.escalated_tasks = (
            None if escalated_tasks is None
            else int(escalated_tasks))
        self.billed_units = (
            None if billed_units is None
            else int(billed_units))
        self.total_cost = (
            None if total_cost is None
            else float(total_cost))
        self.baseline_cost_per_outcome = (
            None if baseline_cost_per_outcome is None
            else float(baseline_cost_per_outcome))
        self.definition_changed = (
            None if definition_changed is None
            else bool(definition_changed))
        self.owner_named = (
            None if owner_named is None
            else bool(owner_named))
        self.arm = arm
        self.system = system
        self.vendor = vendor
        self.synthetic = bool(synthetic)

    @property
    def net_verified_outcomes(self):
        # Verified outcomes that stayed finished.
        # A reopened outcome was billed once and
        # finished zero times.
        if self.verified_outcomes is None:
            return None
        reopened = self.reopened_outcomes or 0
        return self.verified_outcomes - reopened

    @property
    def unreported_fields(self):
        # None means unreported, never a zero.
        fields = []
        for label in (
                "verified_outcomes",
                "reopened_outcomes",
                "escalated_tasks",
                "billed_units",
                "total_cost",
                "baseline_cost_per_outcome",
                "definition_changed",
                "owner_named"):
            if getattr(self, label) is None:
                fields.append(label)
        return tuple(fields)


def _rate(numerator, denominator):
    if numerator is None or not denominator:
        return None
    return numerator / float(denominator)


def audit_ledger(ledger):
    declared = float(ledger.declared_units)
    # Yield is scored over the whole declared unit
    # count. Yield is the claim: a meter that
    # counts ten actions per finished task has a
    # tenth-sized outcome record, whatever the
    # headline unit total says.
    outcome_yield = _rate(ledger.verified_outcomes,
                          ledger.declared_units)
    net_yield = _rate(ledger.net_verified_outcomes,
                      ledger.declared_units)
    units_per_verified = None
    if ledger.verified_outcomes:
        units_per_verified = (
            declared / ledger.verified_outcomes)
    completion_rate = _rate(
        ledger.verified_outcomes,
        ledger.attempted_tasks)
    reopen_rate = _rate(ledger.reopened_outcomes,
                        ledger.verified_outcomes)
    escalation_rate = _rate(ledger.escalated_tasks,
                            ledger.attempted_tasks)
    duplicate_share = (ledger.duplicate_units
                       / declared)
    restatement_share = (
        abs(ledger.restated_prior_units) / declared)
    acquired_share = ledger.acquired_units / declared
    billed_gap_share = None
    if ledger.billed_units is not None:
        billed_gap_share = (
            abs(ledger.billed_units
                - ledger.declared_units) / declared)
    cost_per_verified = None
    if (ledger.total_cost is not None
            and ledger.net_verified_outcomes):
        cost_per_verified = (
            ledger.total_cost
            / ledger.net_verified_outcomes)
    cost_vs_baseline = None
    if (cost_per_verified is not None
            and ledger.baseline_cost_per_outcome):
        cost_vs_baseline = (
            cost_per_verified
            / ledger.baseline_cost_per_outcome)
    # A reported zero reopen count over N verified
    # outcomes bounds the true rate only to about
    # 3/N at 95% confidence (rule of three). A
    # small ledger cannot sign a strong zero.
    zero_reopen_upper_bound = None
    if (ledger.reopened_outcomes == 0
            and ledger.verified_outcomes):
        zero_reopen_upper_bound = min(
            1.0, 3.0 / ledger.verified_outcomes)
    unreported = ledger.unreported_fields
    billed = bool(ledger.billed_units)

    flags = []
    if billed and ledger.verified_outcomes == 0:
        # Invoiced units, zero independently
        # verified finished work.
        flags.append("billed_zero_verified")
    if (billed and outcome_yield is not None
            and outcome_yield
            < YIELD_BLOCK_FLOOR - 1e-9):
        flags.append("yield_below_block")
    elif (outcome_yield is not None
            and outcome_yield
            < YIELD_REVIEW_FLOOR - 1e-9):
        flags.append("yield_low")
    if duplicate_share > DUPLICATE_BLOCK_CEILING + 1e-9:
        flags.append("duplicate_units_high")
    elif duplicate_share > DUPLICATE_REVIEW_CEILING:
        flags.append("duplicate_units")
    if ledger.restated_prior_units != 0:
        if ledger.definition_changed is not True:
            # Prior counts moved and no definition
            # change was disclosed to explain the
            # move.
            if (restatement_share
                    > RESTATEMENT_BLOCK_CEILING
                    + 1e-9):
                flags.append(
                    "undisclosed_restatement_high")
            else:
                flags.append(
                    "undisclosed_restatement")
        else:
            flags.append("restated_prior_units")
    if acquired_share > ACQUIRED_REVIEW_CEILING + 1e-9:
        flags.append("acquired_units_high")
    elif ledger.acquired_units > 0:
        flags.append("acquired_units_included")
    if ledger.unit_basis != "outcome":
        # An activity, mixed or unknown meter is
        # not an outcome meter, however large the
        # unit total.
        flags.append("unit_basis_not_outcome")
    if (reopen_rate is not None
            and reopen_rate
            > REOPEN_REVIEW_CEILING + 1e-9):
        flags.append("reopen_rate_high")
    if (escalation_rate is not None
            and escalation_rate
            > ESCALATION_REVIEW_CEILING + 1e-9):
        flags.append("escalation_rate_high")
    if (billed_gap_share is not None
            and billed_gap_share
            > BILLED_GAP_REVIEW_CEILING + 1e-9):
        flags.append("billed_declared_gap")
    if (cost_vs_baseline is not None
            and cost_vs_baseline > 1.0 + 1e-9):
        flags.append("cost_above_baseline")
    if ledger.owner_named is not True:
        flags.append("owner_not_named")
    if unreported:
        flags.append("unreported_fields")
    if ledger.declared_units < MIN_UNITS:
        flags.append("small_ledger")
    if ledger.synthetic:
        flags.append("synthetic_reference")

    # Billing against zero verified outcomes, a
    # billed yield under the block floor, duplicate
    # counting at scale, or a large undisclosed
    # restatement each block outright, however
    # large the headline unit total looks. The
    # unit total never buys past them.
    if ({"billed_zero_verified",
         "yield_below_block",
         "duplicate_units_high",
         "undisclosed_restatement_high"}
            & set(flags)):
        verdict = "BLOCK"
    elif ({"yield_low",
            "duplicate_units",
            "undisclosed_restatement",
            "restated_prior_units",
            "acquired_units_high",
            "acquired_units_included",
            "unit_basis_not_outcome",
            "reopen_rate_high",
            "escalation_rate_high",
            "billed_declared_gap",
            "cost_above_baseline",
            "owner_not_named",
            "unreported_fields",
            "small_ledger"} & set(flags)):
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "run": ledger.name,
        "arm": ledger.arm,
        "system": ledger.system,
        "vendor": ledger.vendor,
        "synthetic": ledger.synthetic,
        "attempted_tasks": ledger.attempted_tasks,
        "declared_units": ledger.declared_units,
        "unit_basis": ledger.unit_basis,
        "verified_outcomes":
            ledger.verified_outcomes,
        "reopened_outcomes":
            ledger.reopened_outcomes,
        "net_verified_outcomes":
            ledger.net_verified_outcomes,
        "outcome_yield": outcome_yield,
        "net_outcome_yield": net_yield,
        "units_per_verified_outcome":
            units_per_verified,
        "completion_rate": completion_rate,
        "reopen_rate": reopen_rate,
        "zero_reopen_upper_bound":
            zero_reopen_upper_bound,
        "escalated_tasks": ledger.escalated_tasks,
        "escalation_rate": escalation_rate,
        "duplicate_units": ledger.duplicate_units,
        "duplicate_share": duplicate_share,
        "restated_prior_units":
            ledger.restated_prior_units,
        "restatement_share": restatement_share,
        "acquired_units": ledger.acquired_units,
        "acquired_share": acquired_share,
        "billed_units": ledger.billed_units,
        "billed_gap_share": billed_gap_share,
        "total_cost": ledger.total_cost,
        "cost_per_net_verified_outcome":
            cost_per_verified,
        "baseline_cost_per_outcome":
            ledger.baseline_cost_per_outcome,
        "cost_vs_baseline": cost_vs_baseline,
        "definition_changed":
            ledger.definition_changed,
        "owner_named": ledger.owner_named,
        "unreported_fields": unreported,
        "flags": tuple(flags),
        "verdict": verdict,
    }


def _delta(run_receipt, base_receipt, key):
    if (run_receipt[key] is None
            or base_receipt[key] is None):
        return None
    return run_receipt[key] - base_receipt[key]


def compare_ledgers(ledgers, baseline=None):
    """Before-versus-after receipt over one set.

    The baseline is the ledger named by baseline,
    else the one whose arm is "activity_inflated",
    else the first. Reconciliation value (yield
    gained, units per verified outcome moved,
    cost per verified outcome moved) is reported
    as deltas against that baseline, never as
    absolute numbers alone. Ledgers over mismatched
    denominators (different attempted-task pools)
    or different unit bases are an invalid
    comparison: deltas are withheld rather than
    computed across meters that do not divide into
    each other, because the attempted pool and the
    unit basis are the denominators of every rate
    in the receipt.
    """
    if len(ledgers) < 2:
        raise ValueError("need at least two ledgers")
    receipts = [audit_ledger(l) for l in ledgers]
    if baseline is not None:
        matches = [r for r in receipts
                   if r["run"] == baseline]
        if not matches:
            raise ValueError(
                "baseline %r not in ledgers"
                % (baseline,))
        base = matches[0]
    else:
        inflated = [r for r in receipts
                    if r["arm"]
                    == "activity_inflated"]
        base = inflated[0] if inflated else receipts[0]

    flags = []
    mismatched = any(
        r["attempted_tasks"] != base["attempted_tasks"]
        or r["unit_basis"] != base["unit_basis"]
        for r in receipts)
    if mismatched:
        flags.append("mismatched_ledgers")
        flags.append("invalid_comparison")
    if len(set(r["vendor"] for r in receipts)) > 1:
        flags.append("vendors_differ")
    if any("unreported_fields" in r["flags"]
           for r in receipts):
        flags.append("fields_unreported")
    if any("billed_zero_verified" in r["flags"]
           for r in receipts):
        flags.append("billed_zero_verified")

    deltas = {}
    if not mismatched:
        for receipt in receipts:
            if receipt["run"] == base["run"]:
                continue
            deltas[receipt["run"]] = {
                "outcome_yield_delta": _delta(
                    receipt, base, "outcome_yield"),
                "units_per_verified_delta": _delta(
                    receipt, base,
                    "units_per_verified_outcome"),
                "cost_per_verified_delta": _delta(
                    receipt, base,
                    "cost_per_net_verified_outcome"),
                "completion_rate_delta": _delta(
                    receipt, base,
                    "completion_rate"),
            }

    # Cleanest first, BLOCK last. Verdict class
    # ranks first so a high-yield BLOCK ledger
    # never outranks a READY or REVIEW one; then
    # net yield, then cost against baseline, then
    # name order within a class.
    verdict_order = {"READY": 0, "REVIEW": 1,
                     "BLOCK": 2}
    ranked = sorted(
        receipts,
        key=lambda r: (
            verdict_order[r["verdict"]],
            -(r["net_outcome_yield"]
              if r["net_outcome_yield"] is not None
              else -1.0),
            (r["cost_vs_baseline"]
             if r["cost_vs_baseline"] is not None
             else float("inf")),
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
        "ranked_by_reconciliation": [
            r["run"] for r in ranked],
        "cleanest_run": ranked[0]["run"],
        "blocked_runs": [r["run"] for r in receipts
                         if r["verdict"] == "BLOCK"],
        "flags": tuple(flags),
        "verdict": verdict,
    }


def rank_by_reconciliation(ledgers=None):
    """Cleanest reconciliation first, BLOCK last."""
    if ledgers is None:
        ledgers = REFERENCE_LEDGERS
    return compare_ledgers(
        ledgers)["ranked_by_reconciliation"]


def _arm(name, arm, declared, basis, duplicate,
         restated, acquired, verified, reopened,
         escalated, billed, cost, baseline,
         definition, owner):
    return UnitLedger(
        name, 10000, declared, unit_basis=basis,
        duplicate_units=duplicate,
        restated_prior_units=restated,
        acquired_units=acquired,
        verified_outcomes=verified,
        reopened_outcomes=reopened,
        escalated_tasks=escalated,
        billed_units=billed, total_cost=cost,
        baseline_cost_per_outcome=baseline,
        definition_changed=definition,
        owner_named=owner,
        arm=arm, system="control-system",
        vendor="control-vendor", synthetic=True)


# Reference arms are synthetic controls, labelled
# as such. They model the shapes the prior art
# makes possible (activity-inflated billing with
# duplicate counting, an undisclosed restatement
# and acquired-agent units; a mixed meter partway
# to outcome pricing; an outcome meter reconciled
# to verified terminal states; a clean-looking
# ledger whose verified outcomes were never
# reported; a silent vendor billing against zero
# verified outcomes) with round counts over one
# shared synthetic pool of 10,000 attempted tasks.
# They are not Salesforce, Monetizely, FoundrySoft
# or GAI Insights results and not measurements of
# any vendor; the reported findings live in
# PRIOR_ART_REGISTRY, not here.
REFERENCE_LEDGERS = (
    # Activity-inflated shape: 50,000 activity
    # units billed over 4,000 verified outcomes,
    # a tenth counted twice, prior periods
    # restated up by 15,000 with no disclosed
    # definition change, a fifth of units from
    # acquired agents. Blocks several ways.
    _arm("activity-inflated-control",
         "activity_inflated",
         declared=50000, basis="activity",
         duplicate=5000, restated=15000,
         acquired=10000, verified=4000,
         reopened=400, escalated=3000,
         billed=50000, cost=50000.0,
         baseline=6.40, definition=False,
         owner=True),
    # Mixed-meter shape: activity and outcome
    # units folded into one count, yield middling,
    # reopens and escalations high. Caps at
    # REVIEW.
    _arm("mixed-meter-control", "mixed_meter",
         declared=20000, basis="mixed",
         duplicate=0, restated=0, acquired=0,
         verified=7000, reopened=700,
         escalated=3000, billed=20000,
         cost=20000.0, baseline=6.40,
         definition=False, owner=True),
    # Outcome-meter shape: units are defined
    # terminal results, nearly all verified, few
    # reopens, cost per net verified outcome well
    # under the pre-agent baseline. The only
    # READY shape.
    _arm("outcome-meter-control", "outcome_meter",
         declared=8200, basis="outcome",
         duplicate=0, restated=0, acquired=0,
         verified=8000, reopened=160,
         escalated=1000, billed=8200,
         cost=8200.0, baseline=6.40,
         definition=False, owner=True),
    # Unreported-verification shape: the declared
    # ledger looks exactly like the READY arm, but
    # verified outcomes, reopens and escalations
    # were never reported, so the receipt caps at
    # REVIEW. Silence is not a verified outcome.
    _arm("unreported-verification-control",
         "unreported_verification",
         declared=8200, basis="outcome",
         duplicate=0, restated=0, acquired=0,
         verified=None, reopened=None,
         escalated=None, billed=8200,
         cost=8200.0, baseline=6.40,
         definition=False, owner=True),
    # Silent-vendor shape: 30,000 units of unknown
    # basis billed against zero verified outcomes
    # and nothing else reported. Blocks outright.
    _arm("silent-vendor-control", "silent_vendor",
         declared=30000, basis="unknown",
         duplicate=0, restated=0, acquired=0,
         verified=0, reopened=None, escalated=None,
         billed=30000, cost=None, baseline=None,
         definition=None, owner=None),
)
