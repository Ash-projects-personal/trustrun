"""Till bound receipt.

Prior art, credited, not claimed. Darktrace's State of
Cybersecurity in the Retail Sector report (released 2026-12-08;
Opinion Matters survey of 875 retail IT and cybersecurity
professionals in the US, UK, Australia, and Germany, fielded
2026-11-17 to 2026-11-25) owns the survey findings: 44% of
respondents said their organisation already uses AI agents that
can act without human approval in live operations, for example
issuing refunds, changing prices, and placing orders, 42% are
piloting or testing them, only 41% reported a formal AI policy
fully enforced by technical controls, 46% said controls enforce
only part of the policy, and 10% have a formal policy with no
technical controls to enforce it. Those figures are self-reported
survey results commissioned by a security vendor, the governance
figures describe AI policy overall rather than agent controls
specifically, and none of them enters the math here. Retail
agent guardrail products own runtime enforcement on the seller
side: Flytebit builds bounded, recorded, reversible refund,
price-change, promotion, and order-edit actions, and Cortex AI
OS turns refunds, price changes, and promotions into governed
actions with thresholds, approval holds, and a sealed ledger.
Buyer-side governance checklists and vendor-evidence guides
(Trussed's LLM governance tools checklist, SidantiX's buyer
guide, the AI Governance Vendors enforcement-coverage guide)
own the questions a buyer should ask and the evidence to demand.
None of that work, its surveys, products, or guides is claimed
here.

The unclaimed slice built here is the open, deterministic,
buyer-side claim-support receipt over supplied rows only. One
case supplies per-action-type rows (refund, reprice, order,
discount, and similar: transaction count in the period, average
and maximum amount, the approval threshold, whether policy
requires human approval, the enforcement state, and the measured
share of actions actually approved when that was measured) plus
any governance headline claims. The receipt never approves,
blocks, or executes a transaction, never connects to a till,
and never treats the survey percentages above as a rate for any
supplied store. What it recomputes is the arithmetic a
governance headline has to survive: how much money can move
without a human approving it, how much of the action count and
of the money sits under fully enforced technical controls, the
largest single amount that can execute unapproved against its
threshold, the unapproved exposure sitting above the threshold
policy set, and whether the headline claims survive those
numbers and the enforcement state of each row.

Counting bases, stated once. All money is in one supplied
currency unit; the receipt converts nothing. Counts and amounts
describe one supplied period; a per-day figure is reported only
when the period length in days is supplied. Gross money for a
row is transaction count times average amount. Enforcement
states are fully_enforced (technical controls enforce the whole
policy for this action type), partial (controls enforce part of
it), policy_only (a written policy with no technical controls),
none (no policy and no controls), and unknown (not stated).
Approval required means policy requires a human to approve
actions above the approval threshold, or every action when no
threshold is supplied. The largest single unapproved amount is
the approval threshold, capped at the supplied maximum, when
approval is required and fully enforced, because the controls
stop anything larger from executing unapproved; it is zero when
approval is required for every action and fully enforced; in
every other state it is the supplied maximum amount, because
nothing technical stops the largest action from executing
unapproved, and it is None when no maximum was supplied.
Unapproved-capable exposure is the period money that can
execute without approval on a capped-average basis: count times
the smaller of average amount and threshold when approval is
required and fully enforced, zero when every action requires
approval and that is fully enforced, and the full gross money
otherwise. The capped-average basis applies the per-transaction
cap to the average, so it understates capable exposure when
amounts vary around the threshold; it is a floor, not a
measurement. Measured unapproved exposure is gross money times
one minus the measured approved share, and is None when the
approved share was not measured; capable and measured exposure
answer different questions and are never blended. Unapproved
exposure above threshold is count times the part of the average
amount above the threshold, counted only when approval is
required but not fully enforced, because that is the money
policy said needed a human and no control guarantees one; it is
zero when fully enforced, and None when no threshold was
supplied or approval is not required. Enforcement coverage is
the share under fully_enforced controls, weighted by transaction
count and separately by gross money; partial enforcement counts
as not covered, because a control that enforces part of a policy
does not bound the rest. Undefined quantities are None, never
zero and never guessed. Aggregate totals are None when any row
in the case is unmeasured for that quantity, because a partial
sum dressed as a total is how unapproved exposure gets
understated; measured subtotals are reported separately under
their own names. The largest single unapproved amount across a
case is None when any row's largest is unmeasured, because an
unmeasured row could hold the largest; the measured maximum is
reported separately. Duplicate action ids are rejected, because
per-row accounting needs unique rows. A claim naming an action
that was not supplied blocks by name, because the claim was
presented and the receipt judges it.

Headline checks block by name, and independent reasons stack, so
one claim can carry several named blocks. A governed claim for
one action blocks when its enforcement is partial, policy_only,
or none, or when the enforcement state is unknown, because
governed is a claim about technical controls, not about a
written policy. A fully-governed case claim blocks once per
money-moving row that is not fully enforced, and blocks when no
money-moving rows were supplied, because there is then nothing
the claim was checked against. A no-unapproved-action claim is
literal: it blocks for every row whose largest unapproved amount
is above zero, including below-threshold actions a threshold
policy deliberately lets through, when a measured approved share
below one shows unapproved actions happened, and when a row's
largest unapproved amount is unmeasured. A
no-unapproved-above-threshold claim blocks when unapproved
exposure above threshold is above zero, when a row that requires
approval states no threshold, and when that exposure is
unmeasured. An exposure-cap claim blocks when total
unapproved-capable exposure exceeds the claimed cap by more
than tolerance, or when that total is unmeasured; a
single-action cap claim does the same against the largest
single unapproved amount. Coverage claims block when recomputed
count-weighted or money-weighted coverage falls below the
claimed floor by more than tolerance, or when coverage is
unmeasured. A claimed headline value blocks when its label
names no quantity this receipt recomputes, when the named
quantity is unmeasured, or when the value differs from the
recomputed one by more than tolerance. Generic headline labels
(governed, compliant, overall, and similar) always block,
because they name no recomputed quantity. Malformed claims
raise, because a claim that cannot be read cannot be judged.
Tolerances are auditor bars set here, not figures from any
survey or standard: a value claim may differ by at most the
larger of 1 currency unit and 1 percent, and a coverage claim
may fall short by at most half a percentage point.

Structural findings need no claim. A money-moving action whose
policy requires approval but whose enforcement is policy_only or
none blocks outright when transactions occurred, because the
policy is then a statement nothing enforces while money moves.
Partial enforcement of an approval policy, an unknown
enforcement state on a money-moving action, an approval policy
with no threshold stated, and a largest amount above threshold
without full enforcement are reviews. A measured approved share
below one on a row where every action requires approval and
that is fully enforced blocks, because the rows contradict each
other. An empty case is a review, never a pass.

Verdicts are BLOCK when any block fired, REVIEW when no block
fired but a review did, and READY only when neither fired.
READY means the supplied rows and claims are internally
consistent on the stated bases. It does not mean the store is
well governed in the world; the counts, amounts, and
enforcement states are only as good as whoever supplied them.
"""

import math

__all__ = [
    "ActionRow", "SummaryRow", "TillBoundRun",
    "TillBoundReceipt", "audit_till_bound", "audit_run",
    "till_bound_breakdown", "summary", "reference_scenarios",
    "reference_runs", "labeled_rows", "QUANTITY_BASES",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS", "GENERIC_LABELS",
    "ENFORCEMENT_STATES", "MAX_CLAIM_REL_GAP", "MAX_CLAIM_GAP",
    "MAX_COVERAGE_GAP",
]

# Auditor bars, set here. Not survey figures, not standard values.
MAX_CLAIM_REL_GAP = 0.01
MAX_CLAIM_GAP = 1.0
MAX_COVERAGE_GAP = 0.005

ENFORCEMENT_STATES = (
    "fully_enforced", "partial", "policy_only", "none", "unknown",
)

_ENFORCEMENT_ALIASES = {
    "full": "fully_enforced", "fully": "fully_enforced",
    "enforced": "fully_enforced",
    "partially_enforced": "partial", "part": "partial",
    "policy": "policy_only", "written_only": "policy_only",
    "no_controls": "policy_only",
    "no_policy": "none", "absent": "none",
    "unstated": "unknown", "not_stated": "unknown",
}

GENERIC_LABELS = frozenset([
    "success", "overall", "headline", "score", "result",
    "governed", "governance", "compliant", "compliance",
    "coverage", "exposure", "safe", "controlled", "total",
    "value", "impact", "efficiency",
])

CLAIM_LABELS = {
    "total_actions": "action-type rows supplied",
    "money_moving_count": "money-moving action rows",
    "fully_enforced_count": "rows under fully enforced controls",
    "partial_count": "rows under partial enforcement",
    "policy_only_count": "rows with policy and no technical controls",
    "none_count": "rows with no policy and no controls",
    "unknown_enforcement_count": "rows with unstated enforcement",
    "total_transactions": "transactions in the period, all rows",
    "total_gross_money": "gross money in the period, all rows",
    "total_unapproved_capable_exposure":
        "period money that can execute without approval, "
        "capped-average basis",
    "total_measured_unapproved_exposure":
        "period money measured as executed without approval",
    "total_unapproved_above_threshold_exposure":
        "unapproved exposure above the approval threshold",
    "largest_single_unapproved_amount":
        "largest single amount that can execute unapproved",
    "count_weighted_enforcement_coverage":
        "share of transactions under fully enforced controls",
    "money_weighted_enforcement_coverage":
        "share of gross money under fully enforced controls",
}

QUANTITY_BASES = dict(CLAIM_LABELS)

PRIOR_ART_REGISTRY = [
    {"name": "Darktrace State of Cybersecurity in the Retail "
             "Sector (2026-12-08)",
     "owns": "survey of retail agents acting without approval "
             "and governance enforcement rates, n=875",
     "used_here": "credited anchor only; no survey figure "
                  "enters the math"},
    {"name": "Flytebit retail agent engineering",
     "owns": "bounded, recorded, reversible refund, price, "
             "promotion, and order-edit actions",
     "used_here": "not used"},
    {"name": "Cortex AI OS retail agents",
     "owns": "governed refund, price, and promotion actions "
             "with thresholds and approval holds",
     "used_here": "not used"},
    {"name": "buyer-side governance checklists and vendor "
             "evidence guides (Trussed, SidantiX, AI "
             "Governance Vendors)",
     "owns": "questions and evidence to demand from vendors",
     "used_here": "not used"},
]


def _check_id(label, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("%s must be a non-empty string" % label)
    return value


def _check_number(label, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a number" % label)
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("%s must be finite" % label)
    return value


def _check_optional_number(label, value):
    if value is None:
        return None
    return _check_number(label, value)


def _check_positive(label, value):
    value = _check_number(label, value)
    if value <= 0:
        raise ValueError("%s must be positive" % label)
    return value


def _check_optional_nonnegative(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0:
        raise ValueError("%s must not be negative" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    return _check_bool(label, value)


def _check_optional_fraction(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0 or value > 1:
        raise ValueError("%s must be between 0 and 1" % label)
    return value


def _normalise_key(value):
    return str(value).strip().lower().replace(" ", "_").replace("-", "_")


def _check_enforcement(value):
    if value is None:
        return "unknown"
    value = _normalise_key(_check_id("enforcement", value))
    value = _ENFORCEMENT_ALIASES.get(value, value)
    if value not in ENFORCEMENT_STATES:
        raise ValueError(
            "enforcement must be one of: %s"
            % ", ".join(ENFORCEMENT_STATES))
    return value


class ActionRow(object):
    """One supplied action-type row. See module docstring."""

    _FIELDS = (
        "action_id", "action_type", "money_moving",
        "transaction_count", "average_amount", "max_amount",
        "approval_threshold", "approval_required",
        "enforcement", "approved_share",
    )

    def __init__(self, action_id, action_type=None,
                 money_moving=True, transaction_count=None,
                 average_amount=None, max_amount=None,
                 approval_threshold=None, approval_required=None,
                 enforcement=None, approved_share=None):
        self.action_id = _check_id("action_id", action_id)
        if action_type is not None:
            action_type = _normalise_key(
                _check_id("action_type", action_type))
        self.action_type = action_type
        self.money_moving = _check_bool("money_moving", money_moving)
        self.transaction_count = _check_optional_nonnegative(
            "transaction_count", transaction_count)
        self.average_amount = _check_optional_nonnegative(
            "average_amount", average_amount)
        self.max_amount = _check_optional_nonnegative(
            "max_amount", max_amount)
        if self.average_amount is not None \
                and self.max_amount is not None \
                and self.max_amount < self.average_amount:
            raise ValueError(
                "max_amount below average_amount is a contradiction")
        self.approval_threshold = _check_optional_nonnegative(
            "approval_threshold", approval_threshold)
        self.approval_required = _check_optional_bool(
            "approval_required", approval_required)
        self.enforcement = _check_enforcement(enforcement)
        self.approved_share = _check_optional_fraction(
            "approved_share", approved_share)

    def to_dict(self):
        return dict((field, getattr(self, field))
                    for field in self._FIELDS)


_ALIASES = {
    "id": "action_id", "name": "action_id",
    "type": "action_type", "count": "transaction_count",
    "transactions": "transaction_count",
    "avg_amount": "average_amount", "mean_amount": "average_amount",
    "maximum_amount": "max_amount", "largest_amount": "max_amount",
    "threshold": "approval_threshold",
    "requires_approval": "approval_required",
    "enforcement_state": "enforcement",
    "share_approved": "approved_share",
}


def _apply_aliases(row, aliases):
    out = {}
    for key, value in row.items():
        out[aliases.get(key, key)] = value
    return out


def _as_action(row):
    if isinstance(row, ActionRow):
        return row
    if isinstance(row, dict):
        values = _apply_aliases(row, _ALIASES)
        unknown = set(values) - set(ActionRow._FIELDS)
        if unknown:
            raise ValueError("unknown action fields: %s"
                             % ", ".join(sorted(unknown)))
        return ActionRow(**values)
    raise ValueError("action row must be an ActionRow or dict")


def _claim_list(value, label):
    if value is None:
        return []
    if isinstance(value, (str, dict)):
        return [value]
    if isinstance(value, (list, tuple)):
        return list(value)
    raise ValueError("%s must be a list of claims" % label)


def _id_claim(claim, label):
    if isinstance(claim, str):
        return _check_id(label + " action_id", claim)
    if isinstance(claim, dict):
        values = _apply_aliases(claim, _ALIASES)
        if set(values) != {"action_id"}:
            raise ValueError("%s claim must name only action_id"
                             % label)
        return _check_id(label + " action_id", values["action_id"])
    if isinstance(claim, (list, tuple)) and len(claim) == 1:
        return _check_id(label + " action_id", claim[0])
    raise ValueError("%s claim is malformed" % label)


def _check_id_claims(value, label):
    return [_id_claim(claim, label)
            for claim in _claim_list(value, label)]


class SummaryRow(object):
    """Headline claims presented with a case."""

    def __init__(self, claimed_value=None, claimed_label=None,
                 claims_governed=None, claims_fully_governed=None,
                 claims_no_unapproved_action=None,
                 claims_no_unapproved_above_threshold=None,
                 claims_exposure_cap=None,
                 claims_single_action_cap=None,
                 claims_count_coverage_at_least=None,
                 claims_money_coverage_at_least=None):
        self.claimed_value = _check_optional_number(
            "claimed_value", claimed_value)
        if claimed_label is not None:
            claimed_label = _normalise_key(
                _check_id("claimed_label", claimed_label))
        self.claimed_label = claimed_label
        if (self.claimed_value is None) != (self.claimed_label is None):
            raise ValueError(
                "claimed_value and claimed_label must come together")
        self.claims_governed = _check_id_claims(
            claims_governed, "claims_governed")
        self.claims_fully_governed = _check_optional_bool(
            "claims_fully_governed", claims_fully_governed)
        self.claims_no_unapproved_action = _check_optional_bool(
            "claims_no_unapproved_action",
            claims_no_unapproved_action)
        self.claims_no_unapproved_above_threshold = \
            _check_optional_bool(
                "claims_no_unapproved_above_threshold",
                claims_no_unapproved_above_threshold)
        self.claims_exposure_cap = _check_optional_nonnegative(
            "claims_exposure_cap", claims_exposure_cap)
        self.claims_single_action_cap = _check_optional_nonnegative(
            "claims_single_action_cap", claims_single_action_cap)
        self.claims_count_coverage_at_least = \
            _check_optional_fraction(
                "claims_count_coverage_at_least",
                claims_count_coverage_at_least)
        self.claims_money_coverage_at_least = \
            _check_optional_fraction(
                "claims_money_coverage_at_least",
                claims_money_coverage_at_least)


def _as_summary(row):
    if row is None:
        return SummaryRow()
    if isinstance(row, SummaryRow):
        return row
    if isinstance(row, dict):
        return SummaryRow(**row)
    raise ValueError("summary must be a SummaryRow or dict")


class TillBoundRun(object):
    """One case: action rows, a period, and headline claims."""

    def __init__(self, actions=None, period_days=None,
                 summary=None, name=None, **claims):
        self.name = name
        if period_days is None:
            self.period_days = None
        else:
            self.period_days = _check_positive(
                "period_days", period_days)
        self.actions = [_as_action(row) for row in (actions or [])]
        seen = set()
        for row in self.actions:
            if row.action_id in seen:
                raise ValueError("duplicate action_id: %s"
                                 % row.action_id)
            seen.add(row.action_id)
        if claims:
            if summary is not None:
                raise ValueError(
                    "pass claims either in summary or as keywords")
            summary = claims
        self.summary = _as_summary(summary)


def _run_from_dict(row):
    values = dict(row)
    name = values.pop("name", None)
    actions = values.pop("actions", None)
    period_days = values.pop("period_days", None)
    summary = values.pop("summary", None)
    if values and summary is not None:
        raise ValueError("pass claims either in summary or as keys")
    if values:
        summary = values
    return TillBoundRun(actions=actions, period_days=period_days,
                        summary=summary, name=name)


def _as_run(run, name=None):
    if isinstance(run, TillBoundRun):
        if name is not None:
            run.name = name
        return run
    if isinstance(run, dict):
        result = _run_from_dict(run)
        if name is not None:
            result.name = name
        return result
    raise ValueError("run must be a TillBoundRun or dict")


def _fully_enforced_approval(row):
    return row.enforcement == "fully_enforced" \
        and row.approval_required is True


def _action_stats(row):
    count = row.transaction_count
    average = row.average_amount
    gross = None
    if count is not None and average is not None:
        gross = count * average
    bounded = _fully_enforced_approval(row)
    if bounded and row.approval_threshold is None:
        largest_unapproved = 0.0
    elif bounded:
        largest_unapproved = row.approval_threshold
        if row.max_amount is not None:
            largest_unapproved = min(row.max_amount,
                                     row.approval_threshold)
    else:
        largest_unapproved = row.max_amount
    if count is not None and average is not None:
        if bounded and row.approval_threshold is None:
            capable = 0.0
        elif bounded:
            capable = count * min(average, row.approval_threshold)
        else:
            capable = gross
    else:
        capable = None
    measured_unapproved = None
    if gross is not None and row.approved_share is not None:
        measured_unapproved = gross * (1.0 - row.approved_share)
    above_threshold = None
    if row.approval_required is True \
            and row.approval_threshold is not None \
            and count is not None and average is not None:
        if row.enforcement == "fully_enforced":
            above_threshold = 0.0
        else:
            above_threshold = count * max(
                0.0, average - row.approval_threshold)
    largest_excess = None
    if row.max_amount is not None \
            and row.approval_threshold is not None:
        largest_excess = max(0.0, row.max_amount
                             - row.approval_threshold)
    return {
        "action_id": row.action_id,
        "action_type": row.action_type,
        "money_moving": row.money_moving,
        "transaction_count": count,
        "average_amount": average,
        "max_amount": row.max_amount,
        "approval_threshold": row.approval_threshold,
        "approval_required": row.approval_required,
        "enforcement": row.enforcement,
        "approved_share": row.approved_share,
        "gross_money": gross,
        "largest_single_unapproved_amount": largest_unapproved,
        "unapproved_capable_exposure": capable,
        "measured_unapproved_exposure": measured_unapproved,
        "unapproved_above_threshold_exposure": above_threshold,
        "largest_amount_above_threshold": largest_excess,
        "fully_enforced": row.enforcement == "fully_enforced",
    }


def _total(stats, key):
    values = [row[key] for row in stats]
    if not values or any(value is None for value in values):
        return None
    return sum(values)


def _measured_subtotal(stats, key):
    values = [row[key] for row in stats if row[key] is not None]
    return sum(values) if values else None


def _coverage(stats, weight_key):
    weights = [row[weight_key] for row in stats]
    if not weights or any(w is None for w in weights):
        return None
    total = sum(weights)
    if total <= 0:
        return None
    covered = sum(row[weight_key] for row in stats
                  if row["fully_enforced"])
    return covered / total


def _case_stats(run):
    actions = [_action_stats(row) for row in run.actions]
    stats = {
        "period_days": run.period_days,
        "actions": actions,
        "total_actions": len(actions),
        "money_moving_count": sum(
            1 for row in actions if row["money_moving"]),
        "measured_exposure_count": sum(
            1 for row in actions
            if row["unapproved_capable_exposure"] is not None),
    }
    for state in ENFORCEMENT_STATES:
        key = "unknown_enforcement_count" if state == "unknown" \
            else state + "_count"
        stats[key] = sum(1 for row in actions
                         if row["enforcement"] == state)
    totals = {
        "total_transactions": "transaction_count",
        "total_gross_money": "gross_money",
        "total_unapproved_capable_exposure":
            "unapproved_capable_exposure",
        "total_measured_unapproved_exposure":
            "measured_unapproved_exposure",
        "total_unapproved_above_threshold_exposure":
            "unapproved_above_threshold_exposure",
    }
    for total_key, row_key in totals.items():
        stats[total_key] = _total(actions, row_key)
        stats[total_key + "_measured"] = _measured_subtotal(
            actions, row_key)
    largest = [row["largest_single_unapproved_amount"]
               for row in actions]
    measured_largest = [value for value in largest
                        if value is not None]
    stats["largest_single_unapproved_amount_measured"] = \
        max(measured_largest) if measured_largest else None
    if not largest or any(value is None for value in largest):
        stats["largest_single_unapproved_amount"] = None
    else:
        stats["largest_single_unapproved_amount"] = max(largest)
    stats["count_weighted_enforcement_coverage"] = _coverage(
        actions, "transaction_count")
    stats["money_weighted_enforcement_coverage"] = _coverage(
        actions, "gross_money")
    capable = stats["total_unapproved_capable_exposure"]
    if capable is not None and run.period_days is not None:
        stats["total_unapproved_capable_exposure_per_day"] = \
            capable / run.period_days
    else:
        stats["total_unapproved_capable_exposure_per_day"] = None
    return stats


def _fmt(value):
    if value is None:
        return "unmeasured"
    return "%.4g" % value


def _matches(claimed, value):
    if value is None:
        return False
    gap = abs(claimed - value)
    return gap <= max(MAX_CLAIM_GAP, MAX_CLAIM_REL_GAP * abs(value))


def _over_cap(value, cap):
    return value - cap > max(MAX_CLAIM_GAP,
                             MAX_CLAIM_REL_GAP * abs(cap))


def _structural_findings(run, stats, blocks, reviews):
    if not stats["actions"]:
        reviews.append("empty_case: no action rows supplied")
        return
    rows = dict((row.action_id, row) for row in run.actions)
    for entry in stats["actions"]:
        row = rows[entry["action_id"]]
        name = entry["action_id"]
        transacted = row.transaction_count is None \
            or row.transaction_count > 0
        if row.money_moving and row.approval_required is True \
                and row.enforcement in ("policy_only", "none") \
                and transacted:
            blocks.append(
                "unenforced_approval_policy:%s policy requires "
                "approval but enforcement is %s while money moves"
                % (name, row.enforcement))
        if row.money_moving and row.approval_required is True \
                and row.enforcement == "partial":
            reviews.append(
                "partial_approval_enforcement:%s controls enforce "
                "only part of the approval policy" % name)
        if row.money_moving and row.enforcement == "unknown":
            reviews.append(
                "enforcement_unstated:%s enforcement state not "
                "supplied for a money-moving action" % name)
        if row.approval_required is True \
                and row.approval_threshold is None:
            reviews.append(
                "approval_threshold_unstated:%s policy requires "
                "approval with no threshold stated, read as every "
                "action" % name)
        if row.approval_required is True \
                and row.enforcement != "fully_enforced" \
                and entry["largest_amount_above_threshold"] \
                not in (None, 0.0):
            reviews.append(
                "unapproved_above_threshold_possible:%s largest "
                "amount exceeds threshold by %s with enforcement %s"
                % (name,
                   _fmt(entry["largest_amount_above_threshold"]),
                   row.enforcement))
        if _fully_enforced_approval(row) \
                and row.approval_threshold is None \
                and row.approved_share is not None \
                and row.approved_share < 1:
            blocks.append(
                "measured_unapproved_despite_full_enforcement:%s "
                "every action requires approval and that is fully "
                "enforced, but measured approved share is %s"
                % (name, _fmt(row.approved_share)))


def _lookup(stats):
    return dict((row["action_id"], row) for row in stats["actions"])


def _governed_block(name, entry):
    if entry["enforcement"] == "unknown":
        return ("governed_unmeasured:%s enforcement state not "
                "supplied" % name)
    if entry["enforcement"] != "fully_enforced":
        return ("governed_not_fully_enforced:%s enforcement is %s, "
                "not fully enforced" % (name, entry["enforcement"]))
    return None


def _governed_findings(run, stats, blocks):
    entries = _lookup(stats)
    for action_id in run.summary.claims_governed:
        entry = entries.get(action_id)
        if entry is None:
            blocks.append(
                "governed_unknown_action:%s was not supplied"
                % action_id)
            continue
        block = _governed_block(action_id, entry)
        if block:
            blocks.append(block)
    if run.summary.claims_fully_governed:
        money_rows = [row for row in stats["actions"]
                      if row["money_moving"]]
        if not money_rows:
            blocks.append(
                "fully_governed_no_money_moving_rows: claim "
                "presented with no money-moving rows to check")
        for entry in money_rows:
            block = _governed_block(entry["action_id"], entry)
            if block:
                blocks.append(
                    block.replace("governed_", "fully_governed_", 1))


def _no_unapproved_findings(run, stats, blocks):
    if not run.summary.claims_no_unapproved_action:
        return
    for entry in stats["actions"]:
        name = entry["action_id"]
        largest = entry["largest_single_unapproved_amount"]
        if largest is None:
            blocks.append(
                "no_unapproved_unmeasured:%s largest unapproved "
                "amount not supplied" % name)
        elif largest > 0:
            blocks.append(
                "no_unapproved_contradicted:%s amounts up to %s "
                "can execute without approval"
                % (name, _fmt(largest)))
        if entry["approved_share"] is not None \
                and entry["approved_share"] < 1 \
                and entry["transaction_count"] not in (None, 0.0):
            blocks.append(
                "no_unapproved_measured:%s measured approved "
                "share is %s" % (name, _fmt(entry["approved_share"])))


def _no_above_threshold_findings(run, stats, blocks):
    if not run.summary.claims_no_unapproved_above_threshold:
        return
    for entry in stats["actions"]:
        if entry["approval_required"] is not True:
            continue
        name = entry["action_id"]
        if entry["approval_threshold"] is None:
            blocks.append(
                "no_above_threshold_threshold_unstated:%s policy "
                "requires approval with no threshold stated" % name)
            continue
        exposure = entry["unapproved_above_threshold_exposure"]
        if exposure is None:
            blocks.append(
                "no_above_threshold_unmeasured:%s exposure above "
                "threshold is unmeasured" % name)
        elif exposure > 0:
            blocks.append(
                "no_above_threshold_contradicted:%s unapproved "
                "exposure above threshold is %s"
                % (name, _fmt(exposure)))


def _cap_findings(run, stats, blocks):
    cap = run.summary.claims_exposure_cap
    if cap is not None:
        total = stats["total_unapproved_capable_exposure"]
        if total is None:
            blocks.append(
                "exposure_cap_unmeasured: total unapproved-capable "
                "exposure is unmeasured on the supplied rows")
        elif _over_cap(total, cap):
            blocks.append(
                "exposure_cap_exceeded: claimed cap %s, recomputed "
                "unapproved-capable exposure %s"
                % (_fmt(cap), _fmt(total)))
    single = run.summary.claims_single_action_cap
    if single is not None:
        largest = stats["largest_single_unapproved_amount"]
        if largest is None:
            blocks.append(
                "single_action_cap_unmeasured: largest single "
                "unapproved amount is unmeasured on the supplied "
                "rows")
        elif _over_cap(largest, single):
            blocks.append(
                "single_action_cap_exceeded: claimed cap %s, "
                "largest single unapproved amount %s"
                % (_fmt(single), _fmt(largest)))


def _coverage_findings(run, stats, blocks):
    checks = (
        ("count", run.summary.claims_count_coverage_at_least,
         stats["count_weighted_enforcement_coverage"]),
        ("money", run.summary.claims_money_coverage_at_least,
         stats["money_weighted_enforcement_coverage"]),
    )
    for basis, floor, value in checks:
        if floor is None:
            continue
        if value is None:
            blocks.append(
                "%s_coverage_unmeasured: %s-weighted enforcement "
                "coverage is unmeasured on the supplied rows"
                % (basis, basis))
        elif floor - value > MAX_COVERAGE_GAP:
            blocks.append(
                "%s_coverage_below_claim: claimed at least %s, "
                "recomputed %s-weighted coverage %s"
                % (basis, _fmt(floor), basis, _fmt(value)))


def _value_claim_findings(run, stats, blocks):
    label = run.summary.claimed_label
    if label is None:
        return
    claimed = run.summary.claimed_value
    if label in GENERIC_LABELS:
        blocks.append(
            "generic_headline:%s names no recomputed quantity"
            % label)
        return
    if label not in CLAIM_LABELS:
        blocks.append(
            "headline_unknown_quantity:%s is not recomputed here"
            % label)
        return
    value = stats.get(label)
    if value is None:
        blocks.append(
            "headline_unmeasured:%s is unmeasured on the supplied "
            "rows" % label)
    elif not _matches(claimed, value):
        blocks.append(
            "headline_mismatch:%s claimed %s, recomputed %s"
            % (label, _fmt(claimed), _fmt(value)))


class TillBoundReceipt(object):
    """Verdict plus recomputed stats and named findings."""

    def __init__(self, run, stats, blocks, reviews):
        self.run = run
        self.name = run.name
        self.stats = stats
        self.blocks = blocks
        self.reviews = reviews
        if blocks:
            self.verdict = "BLOCK"
        elif reviews:
            self.verdict = "REVIEW"
        else:
            self.verdict = "READY"

    def to_dict(self):
        return {"name": self.name, "verdict": self.verdict,
                "blocks": list(self.blocks),
                "reviews": list(self.reviews), "stats": self.stats}


def audit_till_bound(run, name=None):
    run = _as_run(run, name=name)
    stats = _case_stats(run)
    blocks = []
    reviews = []
    _structural_findings(run, stats, blocks, reviews)
    _governed_findings(run, stats, blocks)
    _no_unapproved_findings(run, stats, blocks)
    _no_above_threshold_findings(run, stats, blocks)
    _cap_findings(run, stats, blocks)
    _coverage_findings(run, stats, blocks)
    _value_claim_findings(run, stats, blocks)
    return TillBoundReceipt(run, stats, blocks, reviews)


audit_run = audit_till_bound


def till_bound_breakdown(run):
    return audit_till_bound(run).stats


def summary(receipt):
    stats = receipt.stats
    return {
        "verdict": receipt.verdict,
        "total_actions": stats["total_actions"],
        "total_unapproved_capable_exposure":
            stats["total_unapproved_capable_exposure"],
        "money_weighted_enforcement_coverage":
            stats["money_weighted_enforcement_coverage"],
        "blocks": list(receipt.blocks),
        "reviews": list(receipt.reviews),
    }


def _action(**overrides):
    values = {"action_id": "refund", "action_type": "refund",
              "money_moving": True, "transaction_count": 1000.0,
              "average_amount": 80.0, "max_amount": 240.0,
              "approval_threshold": 250.0,
              "approval_required": True,
              "enforcement": "fully_enforced",
              "approved_share": None}
    values.update(overrides)
    return ActionRow(**values)


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, claims=None, actions=None, period_days=30.0):
    return TillBoundRun(
        actions=[_action()] if actions is None else actions,
        period_days=period_days,
        summary=claims if claims is not None else SummaryRow(),
        name=name)


def reference_scenarios():
    """Synthetic scenarios with round numbers.

    Default row: 1000 refunds averaging 80, largest 240,
    approval required above 250 and fully enforced. Gross money
    80000, largest unapproved 240 (below the threshold cap),
    unapproved-capable exposure 80000 on the capped-average
    basis, coverage 1.0 on both bases.
    """
    reprice = _action(action_id="reprice", action_type="reprice",
                      transaction_count=500.0,
                      average_amount=40.0, max_amount=900.0,
                      approval_threshold=100.0,
                      enforcement="policy_only")
    return [
        _scenario("clean_governed_ready",
            claims=_claims(claims_governed=["refund"],
                claims_fully_governed=True,
                claims_no_unapproved_above_threshold=True,
                claims_exposure_cap=80000.0,
                claims_single_action_cap=250.0,
                claims_money_coverage_at_least=1.0,
                claimed_value=80000.0,
                claimed_label="total_unapproved_capable_exposure")),
        _scenario("policy_only_governed_block",
            actions=[reprice],
            claims=_claims(claims_governed=["reprice"],
                claims_fully_governed=True)),
        _scenario("no_unapproved_below_threshold_block",
            claims=_claims(claims_no_unapproved_action=True)),
        _scenario("no_unapproved_every_action_approved_ready",
            actions=[_action(approval_threshold=0.0,
                             max_amount=900.0,
                             approved_share=1.0)],
            claims=_claims(claims_no_unapproved_action=True,
                claims_exposure_cap=0.0,
                claims_single_action_cap=0.0)),
        _scenario("exposure_cap_exceeded_block",
            claims=_claims(claims_exposure_cap=50000.0)),
        _scenario("single_action_cap_exceeded_block",
            actions=[reprice],
            claims=_claims(claims_single_action_cap=250.0)),
        _scenario("coverage_below_claim_block",
            actions=[_action(), reprice],
            claims=_claims(claims_count_coverage_at_least=0.9,
                claims_money_coverage_at_least=0.9)),
        _scenario("above_threshold_exposure_block",
            actions=[_action(enforcement="partial",
                             average_amount=300.0,
                             max_amount=900.0)],
            claims=_claims(
                claims_no_unapproved_above_threshold=True)),
        _scenario("measured_unapproved_block",
            actions=[_action(approved_share=0.25)],
            claims=_claims(claims_no_unapproved_action=True,
                claimed_value=60000.0,
                claimed_label="total_measured_unapproved_exposure")),
        _scenario("unknown_enforcement_governed_block",
            actions=[_action(enforcement=None)],
            claims=_claims(claims_governed=["refund"])),
        _scenario("generic_headline_block",
            claims=_claims(claimed_value=1.0,
                claimed_label="governed")),
        _scenario("unknown_action_block",
            claims=_claims(claims_governed=["ghost"])),
        _scenario("unmeasured_exposure_cap_block",
            actions=[_action(average_amount=None)],
            claims=_claims(claims_exposure_cap=80000.0)),
        _scenario("partial_enforcement_review",
            actions=[_action(enforcement="partial")]),
        _scenario("empty_case_review", actions=[]),
    ]


reference_runs = reference_scenarios


def labeled_rows(date="2027-01-01"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying the verdict and the
    recomputed quantities the receipt computed. Synthetic
    throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_till_bound(run)
        stats = receipt.stats
        first = stats["actions"][0] if stats["actions"] else {}
        rows.append({"module": "till_bound_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_actions": stats["total_actions"],
            "total_unapproved_capable_exposure":
                stats["total_unapproved_capable_exposure"],
            "total_measured_unapproved_exposure":
                stats["total_measured_unapproved_exposure"],
            "largest_single_unapproved_amount":
                stats["largest_single_unapproved_amount"],
            "count_weighted_enforcement_coverage":
                stats["count_weighted_enforcement_coverage"],
            "money_weighted_enforcement_coverage":
                stats["money_weighted_enforcement_coverage"],
            "unapproved_capable_exposure":
                first.get("unapproved_capable_exposure"),
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date})
    return rows
