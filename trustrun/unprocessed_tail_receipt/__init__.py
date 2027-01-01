"""Unprocessed tail receipt.

Prior art, credited, not claimed.
AI SOC triage itself is vendor-owned ground:
Microsoft Perception and UnderDefense class
tools already triage alerts, and none of
that is claimed here. The pwnsy SOC Alert
Budget calculator already does rule-level
alert-budget math and counts undispositioned
alerts as untriaged. The ManySignal Alert
Volume Calculator already does aggregate
uninvestigated count, coverage percent, and
estimated true positives missed from volume
and headcount inputs. None of those tools
or their aggregate math is claimed here.
Cybersecurity Insiders with Netskope (2026,
n=921) reported that 42% of respondents say
alerts go uninvestigated; that survey figure
is a credited anchor, never a finding of
this module, and it never enters the math.
The BETH labeled honeypot dataset (Highnam
et al. 2021) is credited as a labeled-data
anchor only; no BETH row or number enters
the math either.

The unclaimed slice built here is the open,
deterministic, per-alert budget-aware
abandonment accounting over supplied alert
rows only. One case supplies the alert rows
in a window (id, disposition, optional
priority, optional ground-truth label,
optional triage minutes), a declared analyst
budget in alerts and/or minutes, and any
headline claims. The receipt recomputes how
many alerts were processed, how many sit in
the unprocessed tail, how many labeled true
incidents were abandoned in that tail, how
much of the tail is unlabeled and therefore
unknown-risk, what the declared budget
implied against what was actually processed,
what clearing the tail would still take, and
whether processing respected the declared
priority order.

Counting bases, stated once. The named
denominator for coverage is all alerts in
the window: coverage share is processed
alerts over total alerts, and unprocessed
share is the tail over the same total. The
abandoned share denominator is labeled true
incidents only. An unlabeled alert is never
assumed benign: unlabeled tail alerts are
counted separately as unknown-risk, and no
label is invented for them. Duplicate alert
ids are rejected, because per-alert
accounting needs unique rows.

Budget bases, stated once. A budget in
alerts caps the processed count; a budget in
minutes caps the triage minutes spent on
processed alerts. When both are supplied,
both bind: processing is over budget when
either cap is exceeded, and the binding
budget named in the receipt is the one with
the higher utilisation (processed over
budget), or "both" on a tie. Minutes spent
on processed alerts is the sum of supplied
per-alert minutes only when every processed
alert carries minutes (zero when none were
processed); otherwise it is None, never
estimated from an average. The same rule
holds for minutes needed to clear the tail:
the sum over tail alerts when every tail
alert carries minutes (zero for an empty
tail), else None. A minutes-only budget
implies no alert-count capacity, so that
capacity is None rather than guessed from a
minutes-per-alert average.

Priority bases, stated once. priority_rank
is a triage order: lower ranks are worked
first. priority_score is the opposite
direction: higher scores are worked first.
When any row carries a rank, rank is the
ordering basis; otherwise score is. A
priority inversion is one pair: a processed
alert of lower priority than a labeled true
incident sitting unprocessed in the tail.
The receipt counts such pairs and names the
alert ids involved. It also reports the
wider count of processed alerts sitting
ahead of any higher-priority tail alert,
labelled or not. With no priority supplied,
or with priority missing on a row the check
needs, the inversion count is None, never
zero and never guessed.

Headline checks block by name: an "all
alerts investigated" claim signed while any
alert is unprocessed, a "no true incidents
missed" claim signed while labeled true
incidents sit in the tail, and a claimed
coverage rate that differs from the
recomputed share its label promises by more
than half a percentage point. An unprocessed
tail, abandoned true incidents, an unlabeled
tail, priority inversions, over-budget
processing, and a missing budget review by
name. Undefined quantities are None, never
zero and never guessed: every share on a
zero denominator, the abandoned share with
no labeled true incidents, and minutes
quantities the supplied rows do not measure.
An empty window is a valid case, like a
zero-delay case: counts are zero and shares
are None.

Scope: a deterministic auditor over supplied
rows. It judges the accounting and the
headline, not whether triage was good,
whether a label was right, or whether the
budget was well set. The claim-matching
tolerance is an auditor bar set here, not a
finding from the credited work. The
reference scenarios are deterministic
synthetic stub cases with round numbers,
labelled synthetic. They are not
measurements of any SOC, tool, or dataset.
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
# Bar comparisons allow float dust.
BAR_EPSILON = 1e-9

# Claimed headline labels the receipt can
# check, normalised, mapped to the quantity
# each label promises. Generic success labels
# promise full coverage, so a generic headline
# that matches the coverage share while a tail
# sits unprocessed blocks.
CLAIM_LABELS = {
    "coverage_share": "coverage_share",
    "coverage_rate": "coverage_share",
    "processed_share": "coverage_share",
    "investigated_share": "coverage_share",
    "unprocessed_share": "unprocessed_share",
    "tail_share": "unprocessed_share",
    "abandoned_true_incident_share":
        "abandoned_share_of_labeled_true_incidents",
    "abandoned_share":
        "abandoned_share_of_labeled_true_incidents",
    "true_incident_coverage_share":
        "true_incident_coverage_share",
    "labeled_share": "labeled_share",
    "unlabeled_share": "unlabeled_share",
    "success": "coverage_share",
    "overall": "coverage_share",
    "headline": "coverage_share",}
_GENERIC_LABELS = ("success", "overall", "headline")

# Denominators, stated once so every rate in
# the receipt can be re-checked by hand.
RATE_DENOMINATORS = {
    "coverage_share":
        "processed alerts / all alerts in window; "
        "None when the window holds no alerts",
    "unprocessed_share":
        "unprocessed alerts / all alerts in window; "
        "None when the window holds no alerts",
    "labeled_share":
        "alerts with a ground-truth label / all "
        "alerts in window; None when the window "
        "holds no alerts",
    "unlabeled_share":
        "alerts without a ground-truth label / all "
        "alerts in window; None when the window "
        "holds no alerts",
    "abandoned_share_of_labeled_true_incidents":
        "labeled true incidents in the unprocessed "
        "tail / labeled true incidents; None when "
        "no labeled true incidents were supplied",
    "true_incident_coverage_share":
        "labeled true incidents processed / labeled "
        "true incidents; None when no labeled true "
        "incidents were supplied",
    "unlabeled_unprocessed_share_of_tail":
        "unlabeled unprocessed alerts / unprocessed "
        "alerts; None when the tail is empty",
    "budget_utilization_alerts":
        "processed alerts / declared budget in "
        "alerts; None when no alert budget was "
        "declared or the declared budget is zero",
    "budget_utilization_minutes":
        "minutes spent on processed alerts / "
        "declared budget in minutes; None when no "
        "minutes budget was declared, the declared "
        "budget is zero, or minutes spent is not "
        "measured by the supplied rows",}

PRIOR_ART_REGISTRY = (
    {"name": "Microsoft Perception / UnderDefense class tools",
        "source": "vendor AI SOC triage tools",
        "date": None,
        "owns": "AI SOC triage itself",
        "not_claimed": ("alert triage and every vendor "
            "tool in that class; no figure from them "
            "enters this receipt's math"),},
    {"name": "pwnsy SOC Alert Budget calculator",
        "source": "pwnsy",
        "date": None,
        "owns": ("rule-level alert-budget math; counts "
            "undispositioned alerts as untriaged"),
        "not_claimed": ("the calculator and its "
            "rule-level budget math; no figure from "
            "it enters this receipt"),},
    {"name": "ManySignal Alert Volume Calculator",
        "source": "ManySignal",
        "date": None,
        "owns": ("aggregate uninvestigated count, "
            "coverage percent, and estimated true "
            "positives missed from volume and "
            "headcount inputs"),
        "not_claimed": ("the calculator and its "
            "aggregate estimates; no figure from it "
            "enters this receipt"),},
    {"name": "Cybersecurity Insiders with Netskope 2026",
        "source": "Cybersecurity Insiders with Netskope",
        "date": "2026",
        "owns": ("survey (n=921): 42% report alerts go "
            "uninvestigated"),
        "not_claimed": ("the survey and every number "
            "in it; the 42% anchor never enters this "
            "receipt's math"),},
    {"name": "BETH labeled honeypot dataset",
        "source": "Highnam et al. 2021",
        "date": "2021",
        "owns": "labeled honeypot alert dataset",
        "not_claimed": ("the dataset and its labels; "
            "credited as a labeled-data anchor only, "
            "never in this receipt's math"),},)

_PROCESSED_WORDS = ("processed", "investigated",
    "triaged", "dispositioned", "disposed")
_UNPROCESSED_WORDS = ("unprocessed", "uninvestigated",
    "untriaged", "undispositioned", "abandoned",
    "pending")
_TRUE_WORDS = ("true_incident", "incident", "true",
    "tp", "true_positive")
_FALSE_WORDS = ("not_incident", "benign", "false",
    "fp", "false_positive", "non_incident")
_UNLABELED_WORDS = ("unlabeled", "unlabelled",
    "unknown", "none", "")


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


def _check_non_negative(label, value):
    value = _check_number(label, value)
    if value < 0:
        raise ValueError("%s must be non-negative" % label)
    return value


def _check_optional_non_negative(label, value):
    if value is None:
        return None
    return _check_non_negative(label, value)


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _normalise_key(value):
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _check_disposition(value):
    if not isinstance(value, str):
        raise ValueError(
            "disposition must be 'processed' or 'unprocessed'")
    word = _normalise_key(value)
    if word in _PROCESSED_WORDS:
        return "processed"
    if word in _UNPROCESSED_WORDS:
        return "unprocessed"
    raise ValueError(
        "disposition must be 'processed' or 'unprocessed', "
        "got %r" % (value,))


def _check_label(value):
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        word = _normalise_key(value)
        if word in _TRUE_WORDS:
            return True
        if word in _FALSE_WORDS:
            return False
        if word in _UNLABELED_WORDS:
            return None
    raise ValueError(
        "is_true_incident must be True, False, or None, "
        "got %r" % (value,))


def _check_count(label, value):
    value = _check_non_negative(label, value)
    if value != int(value):
        raise ValueError("%s must be a whole number" % label)
    return int(value)


def _check_optional_count(label, value):
    if value is None:
        return None
    return _check_count(label, value)


@dataclass
class AlertRow(object):
    """One supplied alert row.

    disposition is "processed" or "unprocessed"
    (synonyms such as "investigated" and
    "untriaged" normalise to those two).
    priority_rank is a triage order, lower
    worked first; priority_score is the
    opposite, higher worked first. Either may
    be None when no order was declared.
    is_true_incident is the ground-truth label:
    True, False, or None when unlabeled; an
    unlabeled alert is never assumed benign.
    triage_minutes is the supplied per-alert
    triage time, or None when not supplied.
    """

    alert_id: object
    disposition: object
    priority_rank: object = None
    priority_score: object = None
    is_true_incident: object = None
    triage_minutes: object = None

    def __post_init__(self):
        self.alert_id = _check_id("alert_id", self.alert_id)
        self.disposition = _check_disposition(self.disposition)
        self.priority_rank = _check_optional_non_negative(
            "priority_rank", self.priority_rank)
        self.priority_score = _check_optional_number(
            "priority_score", self.priority_score)
        self.is_true_incident = _check_label(self.is_true_incident)
        self.triage_minutes = _check_optional_non_negative(
            "triage_minutes", self.triage_minutes)


@dataclass
class BudgetRow(object):
    """The declared analyst budget.

    budget_alerts caps the processed count;
    budget_minutes caps triage minutes spent
    on processed alerts. Either may be None
    when not declared. When both are declared
    both bind, and the receipt names the one
    with the higher utilisation as binding.
    """

    budget_alerts: object = None
    budget_minutes: object = None

    def __post_init__(self):
        self.budget_alerts = _check_optional_count(
            "budget_alerts", self.budget_alerts)
        self.budget_minutes = _check_optional_non_negative(
            "budget_minutes", self.budget_minutes)


# Short aliases accepted in supplied dicts,
# renamed to the canonical field. Supplying
# both an alias and its canonical field is
# an error, never a silent pick.
_ALERT_ALIASES = {
    "id": "alert_id",
    "status": "disposition",
    "rank": "priority_rank",
    "triage_order": "priority_rank",
    "score": "priority_score",
    "priority": "priority_rank",
    "true_incident": "is_true_incident",
    "label": "is_true_incident",
    "minutes": "triage_minutes",}
# No bare "alerts" or "minutes" alias here:
# "alerts" is the run's own top-level key.
_BUDGET_ALIASES = {
    "alert_budget": "budget_alerts",
    "minute_budget": "budget_minutes",}
_SUMMARY_ALIASES = {
    "all_alerts_investigated":
        "claims_all_alerts_investigated",
    "claims_all_investigated":
        "claims_all_alerts_investigated",
    "no_true_incidents_missed":
        "claims_no_true_incidents_missed",
    "claimed_rate": "claimed_coverage_rate",}


def _apply_aliases(row, aliases):
    row = dict(row)
    for alias, canonical in aliases.items():
        if alias in row:
            if canonical in row:
                raise ValueError(
                    "supply %s or %s, not both"
                    % (canonical, alias))
            row[canonical] = row.pop(alias)
    return row


def _as_alert(row):
    if isinstance(row, AlertRow):
        return row
    if isinstance(row, dict):
        try:
            return AlertRow(
                **_apply_aliases(row, _ALERT_ALIASES))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError("alert row must be an AlertRow or dict")


def _as_budget(row):
    if row is None:
        return BudgetRow()
    if isinstance(row, BudgetRow):
        return row
    if isinstance(row, dict):
        try:
            return BudgetRow(
                **_apply_aliases(row, _BUDGET_ALIASES))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError("budget must be a BudgetRow or dict")


@dataclass
class SummaryRow(object):
    """The run-level claims as presented.

    claims_all_alerts_investigated and
    claims_no_true_incidents_missed are the
    headline claims. claimed_coverage_rate is
    a claimed headline number, a fraction
    between 0 and 1, and claimed_label says
    what it promises; with no label supplied
    the field name itself promises the
    coverage share.
    """

    window: str = "window"
    claims_all_alerts_investigated: object = False
    claims_no_true_incidents_missed: object = False
    claimed_coverage_rate: object = None
    claimed_label: object = None

    def __post_init__(self):
        self.window = _check_id("window", self.window)
        self.claims_all_alerts_investigated = _check_bool(
            "claims_all_alerts_investigated",
            self.claims_all_alerts_investigated)
        self.claims_no_true_incidents_missed = _check_bool(
            "claims_no_true_incidents_missed",
            self.claims_no_true_incidents_missed)
        rate = _check_optional_number(
            "claimed_coverage_rate", self.claimed_coverage_rate)
        if rate is not None and not 0 <= rate <= 1:
            raise ValueError(
                "claimed_coverage_rate must be between "
                "0 and 1")
        self.claimed_coverage_rate = rate
        self.claimed_label = _check_optional_id(
            "claimed_label", self.claimed_label)


def _as_summary(row):
    if isinstance(row, SummaryRow):
        return row
    if isinstance(row, dict):
        try:
            return SummaryRow(
                **_apply_aliases(row, _SUMMARY_ALIASES))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError("summary row must be a SummaryRow or dict")


@dataclass
class UnprocessedTailRun(object):
    """One supplied unprocessed-tail case.

    alerts is the list of AlertRow (or dict)
    rows in the window; an empty list is a
    valid empty window. budget is one
    BudgetRow (or dict), or None when no
    budget was declared. summary may be one
    SummaryRow, a list of them, or None when
    no headline was presented.
    """

    name: str = "unprocessed_tail_run"
    alerts: object = None
    budget: object = None
    summary: object = None
    synthetic: object = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        if self.alerts is None:
            raise ValueError("alerts must be supplied")
        if not isinstance(self.alerts, (list, tuple)):
            raise ValueError("alerts must be a list of rows")
        alerts = [_as_alert(row) for row in self.alerts]
        seen = set()
        for alert in alerts:
            if alert.alert_id in seen:
                raise ValueError(
                    "duplicate alert id %r" % alert.alert_id)
            seen.add(alert.alert_id)
        self.alerts = alerts
        self.budget = _as_budget(self.budget)
        summary = self.summary
        if summary is None:
            summaries = []
        elif isinstance(summary, (list, tuple)):
            summaries = [_as_summary(row) for row in summary]
        else:
            summaries = [_as_summary(summary)]
        self.summary_rows = summaries
        self.summary = summaries[0] if summaries else None
        self.synthetic = _check_bool("synthetic", self.synthetic)


_BUDGET_KEYS = ("budget_alerts", "budget_minutes")
_SUMMARY_KEYS = (
    "claims_all_alerts_investigated",
    "claims_no_true_incidents_missed",
    "claimed_coverage_rate", "claimed_label")


def _run_from_dict(row):
    row = dict(row)
    # Flat supplied budget and summary values
    # split out; nested budget/summary win by
    # being explicit, and mixing the two forms
    # for the same side is an error.
    flat_budget = {}
    for key in list(row):
        if key in _BUDGET_KEYS or key in _BUDGET_ALIASES:
            flat_budget[key] = row.pop(key)
    flat_summary = {}
    for key in list(row):
        if key in _SUMMARY_KEYS or key in _SUMMARY_ALIASES:
            flat_summary[key] = row.pop(key)
    if flat_budget:
        if "budget" in row:
            raise ValueError(
                "supply budget nested or flat, not both")
        row["budget"] = flat_budget
    if flat_summary:
        if "summary" in row:
            raise ValueError(
                "supply summary nested or flat, not both")
        row["summary"] = flat_summary
    try:
        return UnprocessedTailRun(**row)
    except TypeError as error:
        raise ValueError(str(error))


def _as_run(run, name=None):
    if isinstance(run, UnprocessedTailRun):
        result = run
    elif isinstance(run, dict):
        result = _run_from_dict(run)
    elif isinstance(run, (list, tuple)):
        # A bare list of alert rows: no budget
        # declared, no headline presented.
        result = UnprocessedTailRun(alerts=list(run))
    else:
        raise ValueError(
            "run must be an UnprocessedTailRun, dict, "
            "or a list of alert rows")
    if name is not None:
        result = UnprocessedTailRun(name=name,
            alerts=result.alerts, budget=result.budget,
            summary=result.summary_rows,
            synthetic=result.synthetic)
    return result


def _ratio(numerator, denominator):
    if denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _minutes_sum(rows):
    """Sum of supplied minutes, or None.

    Zero for no rows. None when any row lacks
    minutes, so a partial sum never poses as
    the whole quantity.
    """
    if not rows:
        return 0.0
    if any(row.triage_minutes is None for row in rows):
        return None
    return sum(row.triage_minutes for row in rows)


def _priority_basis(alerts):
    if any(row.priority_rank is not None for row in alerts):
        return "priority_rank"
    if any(row.priority_score is not None for row in alerts):
        return "priority_score"
    return None


def _higher_priority(first, second, basis):
    """True when first outranks second."""
    if basis == "priority_rank":
        return first.priority_rank < second.priority_rank
    return first.priority_score > second.priority_score


def _inversion_pairs(processed, tail_rows, basis):
    """Pairs where a processed alert jumped a tail row.

    None when no basis was declared or a row
    the check needs carries no basis value.
    """
    if basis is None:
        return None
    needed = list(processed) + list(tail_rows)
    if any(getattr(row, basis) is None for row in needed):
        return None
    pairs = []
    for done in processed:
        for waiting in tail_rows:
            if _higher_priority(waiting, done, basis):
                pairs.append([done.alert_id, waiting.alert_id])
    return pairs


def _case_stats(run):
    alerts = run.alerts
    budget = run.budget
    processed = [row for row in alerts
        if row.disposition == "processed"]
    tail = [row for row in alerts
        if row.disposition == "unprocessed"]
    labeled = [row for row in alerts
        if row.is_true_incident is not None]
    unlabeled = [row for row in alerts
        if row.is_true_incident is None]
    true_incidents = [row for row in labeled
        if row.is_true_incident]
    non_incidents = [row for row in labeled
        if not row.is_true_incident]
    true_processed = [row for row in true_incidents
        if row.disposition == "processed"]
    true_abandoned = [row for row in true_incidents
        if row.disposition == "unprocessed"]
    unlabeled_tail = [row for row in unlabeled
        if row.disposition == "unprocessed"]

    total = len(alerts)
    processed_count = len(processed)
    tail_count = len(tail)

    minutes_spent = _minutes_sum(processed)
    minutes_to_clear = _minutes_sum(tail)
    minutes_all = _minutes_sum(alerts)

    budget_alerts = budget.budget_alerts
    budget_minutes = budget.budget_minutes
    over_alerts = None
    if budget_alerts is not None:
        over_alerts = processed_count > budget_alerts
    over_minutes = None
    if budget_minutes is not None and minutes_spent is not None:
        over_minutes = minutes_spent > budget_minutes + BAR_EPSILON
    declared = [flag for flag in (over_alerts, over_minutes)
        if flag is not None]
    over_budget = any(declared) if declared else None
    if budget_alerts is None and budget_minutes is None:
        budget_status = "no_budget_declared"
    elif over_budget:
        budget_status = "over_budget"
    elif over_budget is None:
        budget_status = "budget_unverifiable"
    else:
        budget_status = "within_budget"

    utilization_alerts = _ratio(processed_count, budget_alerts)
    utilization_minutes = None
    if minutes_spent is not None:
        utilization_minutes = _ratio(
            minutes_spent, budget_minutes)
    binding_budget = None
    if budget_alerts is not None and budget_minutes is not None:
        # Both bind; name the tighter one. A zero
        # budget with work done against it is
        # tighter than any finite utilisation.
        def _tightness(utilization, over):
            if utilization is not None:
                return utilization
            return float("inf") if over else 0.0
        tight_alerts = _tightness(utilization_alerts, over_alerts)
        tight_minutes = _tightness(
            utilization_minutes, over_minutes)
        if abs(tight_alerts - tight_minutes) <= BAR_EPSILON:
            binding_budget = "both"
        elif tight_alerts > tight_minutes:
            binding_budget = "alerts"
        else:
            binding_budget = "minutes"
    elif budget_alerts is not None:
        binding_budget = "alerts"
    elif budget_minutes is not None:
        binding_budget = "minutes"

    basis = _priority_basis(alerts)
    inversion_pairs = _inversion_pairs(
        processed, true_abandoned, basis)
    general_pairs = _inversion_pairs(processed, tail, basis)

    summary_row = run.summary
    return {
        "total_alerts": total,
        "processed_count": processed_count,
        "unprocessed_count": tail_count,
        "coverage_share": _ratio(processed_count, total),
        "unprocessed_share": _ratio(tail_count, total),
        "processed_alert_ids":
            [row.alert_id for row in processed],
        "unprocessed_alert_ids":
            [row.alert_id for row in tail],
        "labeled_count": len(labeled),
        "unlabeled_count": len(unlabeled),
        "labeled_share": _ratio(len(labeled), total),
        "unlabeled_share": _ratio(len(unlabeled), total),
        "labeled_processed_count": len(
            [row for row in labeled
             if row.disposition == "processed"]),
        "labeled_unprocessed_count": len(
            [row for row in labeled
             if row.disposition == "unprocessed"]),
        "unlabeled_processed_count": len(
            [row for row in unlabeled
             if row.disposition == "processed"]),
        "unlabeled_unprocessed_count": len(unlabeled_tail),
        "unlabeled_unprocessed_ids":
            [row.alert_id for row in unlabeled_tail],
        "unlabeled_unprocessed_share_of_tail":
            _ratio(len(unlabeled_tail), tail_count),
        "true_incident_count": len(true_incidents),
        "true_incidents_processed": len(true_processed),
        "true_incidents_abandoned": len(true_abandoned),
        "abandoned_true_incident_count": len(true_abandoned),
        "abandoned_true_incident_ids":
            [row.alert_id for row in true_abandoned],
        "abandoned_share_of_labeled_true_incidents":
            _ratio(len(true_abandoned), len(true_incidents)),
        "true_incident_coverage_share":
            _ratio(len(true_processed), len(true_incidents)),
        "labeled_non_incident_count": len(non_incidents),
        "labeled_non_incidents_processed": len(
            [row for row in non_incidents
             if row.disposition == "processed"]),
        "labeled_non_incidents_unprocessed": len(
            [row for row in non_incidents
             if row.disposition == "unprocessed"]),
        "budget_alerts": budget_alerts,
        "budget_minutes": budget_minutes,
        "binding_budget": binding_budget,
        "budget_status": budget_status,
        "budget_implied_processed_capacity_alerts":
            budget_alerts,
        "budget_utilization_alerts": utilization_alerts,
        "budget_utilization_minutes": utilization_minutes,
        "processed_minus_budget_alerts": (
            processed_count - budget_alerts
            if budget_alerts is not None else None),
        "remaining_budget_alerts": (
            budget_alerts - processed_count
            if budget_alerts is not None else None),
        "minutes_spent_on_processed": minutes_spent,
        "minutes_spent_minus_budget_minutes": (
            minutes_spent - budget_minutes
            if minutes_spent is not None
            and budget_minutes is not None else None),
        "remaining_budget_minutes": (
            budget_minutes - minutes_spent
            if minutes_spent is not None
            and budget_minutes is not None else None),
        "over_budget": over_budget,
        "over_budget_alerts": over_alerts,
        "over_budget_minutes": over_minutes,
        "additional_alerts_needed_to_clear_tail": tail_count,
        "additional_minutes_needed_to_clear_tail":
            minutes_to_clear,
        "total_minutes_to_process_all_alerts": minutes_all,
        "processed_with_triage_minutes_count": len(
            [row for row in processed
             if row.triage_minutes is not None]),
        "unprocessed_with_triage_minutes_count": len(
            [row for row in tail
             if row.triage_minutes is not None]),
        "priority_order_supplied": basis is not None,
        "priority_order_basis": basis,
        "priority_inversion_count": (
            len(inversion_pairs)
            if inversion_pairs is not None else None),
        "priority_inversion_pairs": inversion_pairs,
        "priority_inversion_processed_ids": (
            sorted(set(pair[0] for pair in inversion_pairs))
            if inversion_pairs is not None else None),
        "priority_inversion_abandoned_ids": (
            sorted(set(pair[1] for pair in inversion_pairs))
            if inversion_pairs is not None else None),
        "priority_order_respected": (
            len(inversion_pairs) == 0
            if inversion_pairs is not None else None),
        "general_priority_inversion_count": (
            len(general_pairs)
            if general_pairs is not None else None),
        "claims_all_alerts_investigated": bool(
            summary_row
            and summary_row.claims_all_alerts_investigated),
        "claims_no_true_incidents_missed": bool(
            summary_row
            and summary_row.claims_no_true_incidents_missed),
        "claimed_coverage_rate": (
            summary_row.claimed_coverage_rate
            if summary_row else None),
        "claimed_label": (summary_row.claimed_label
            if summary_row else None),
        "summary_count": len(run.summary_rows),
        "count_basis": {
            "coverage_share":
                "processed alerts over all alerts in "
                "the window, the named denominator",
            "abandoned_true_incidents":
                "labeled true incidents with an "
                "unprocessed disposition; unlabeled "
                "tail alerts are unknown-risk, never "
                "assumed benign",
            "budget":
                "a budget in alerts caps the processed "
                "count and a budget in minutes caps "
                "minutes spent on processed alerts; "
                "when both are declared both bind and "
                "the binding budget is the one with "
                "the higher utilisation",
            "minutes_quantities":
                "sums of supplied per-alert minutes "
                "only when every alert in the group "
                "carries minutes, zero for an empty "
                "group, otherwise None",
            "priority_inversions":
                "pairs of a processed alert with a "
                "labeled true incident of higher "
                "declared priority left unprocessed; "
                "None when no order was declared or a "
                "needed row carries no priority value",
        },
    }


def _matches(claimed, value):
    return (value is not None
        and abs(claimed - value) <= MAX_CLAIM_GAP + BAR_EPSILON)


def _fmt(value):
    if value is None:
        return "undeclared"
    return "%.4f" % value if isinstance(value, float) else str(value)


def _minutes(value):
    return "%g" % value


def _structural_findings(stats):
    """Reviews for the recomputed structure.

    A tail, an abandoned incident, or an
    over-budget window is a fact to flag, not
    a misstatement by itself; it blocks only
    through a headline claim that denies it.
    """
    reviews = []
    if stats["unprocessed_count"] > 0:
        reviews.append("unprocessed_tail: %d of %d alert(s) "
            "unprocessed, unprocessed share %s, coverage "
            "share %s on all alerts in window"
            % (stats["unprocessed_count"],
               stats["total_alerts"],
               _fmt(stats["unprocessed_share"]),
               _fmt(stats["coverage_share"])))
    if stats["true_incidents_abandoned"] > 0:
        reviews.append(
            "abandoned_true_incidents: %d of %d labeled "
            "true incident(s) abandoned in the "
            "unprocessed tail (%s), abandoned share %s"
            % (stats["true_incidents_abandoned"],
               stats["true_incident_count"],
               ", ".join(stats["abandoned_true_incident_ids"]),
               _fmt(stats[
                   "abandoned_share_of_labeled_true_incidents"])))
    if stats["unlabeled_unprocessed_count"] > 0:
        reviews.append(
            "unlabeled_unprocessed_tail: %d unprocessed "
            "alert(s) carry no ground-truth label (%s); "
            "unknown-risk, never assumed benign"
            % (stats["unlabeled_unprocessed_count"],
               ", ".join(stats["unlabeled_unprocessed_ids"])))
    if (stats["priority_inversion_count"] is not None
            and stats["priority_inversion_count"] > 0):
        reviews.append(
            "priority_inversions: %d inversion pair(s) on "
            "%s; processed alert(s) %s were worked while "
            "higher-priority labeled true incident(s) %s "
            "sat unprocessed"
            % (stats["priority_inversion_count"],
               stats["priority_order_basis"],
               ", ".join(
                   stats["priority_inversion_processed_ids"]),
               ", ".join(
                   stats["priority_inversion_abandoned_ids"])))
    if stats["over_budget"]:
        reviews.append(
            "over_budget_processing: processed %d alert(s) "
            "against a declared budget of %s alert(s) and "
            "%s minute(s) spent against %s minute(s); "
            "binding budget %s"
            % (stats["processed_count"],
               _fmt(stats["budget_alerts"]),
               _minutes(stats["minutes_spent_on_processed"])
               if stats["minutes_spent_on_processed"]
               is not None else "undeclared",
               _minutes(stats["budget_minutes"])
               if stats["budget_minutes"] is not None
               else "undeclared",
               stats["binding_budget"]))
    if stats["budget_status"] == "no_budget_declared":
        reviews.append("no_budget_declared: no analyst "
            "budget in alerts or minutes was declared, "
            "so budget accounting is undeclared")
    if stats["budget_status"] == "budget_unverifiable":
        reviews.append("budget_minutes_unverifiable: a "
            "minutes budget was declared but minutes "
            "spent on processed alerts is not measured "
            "by the supplied rows")
    return reviews


def _claim_findings(stats, blocks, reviews):
    if stats["summary_count"] == 0:
        reviews.append("no_claims_summary: no summary row "
            "supplied; headline claims are undeclared")
        return
    if stats["summary_count"] > 1:
        reviews.append("duplicate_claims_summary: %d "
            "summary rows supplied; the first is checked"
            % stats["summary_count"])
    if stats["claims_all_alerts_investigated"]:
        if stats["unprocessed_count"] > 0:
            blocks.append(
                "all_alerts_investigated_claim_over_"
                "unprocessed_tail: headline claims all "
                "alerts investigated while %d of %d "
                "alert(s) are unprocessed, coverage "
                "share %s"
                % (stats["unprocessed_count"],
                   stats["total_alerts"],
                   _fmt(stats["coverage_share"])))
    if stats["claims_no_true_incidents_missed"]:
        if stats["true_incidents_abandoned"] > 0:
            blocks.append(
                "no_true_incidents_missed_claim_over_"
                "abandoned_true_incidents: headline "
                "claims no true incidents missed while "
                "%d labeled true incident(s) sit in the "
                "unprocessed tail (%s)"
                % (stats["true_incidents_abandoned"],
                   ", ".join(
                       stats["abandoned_true_incident_ids"])))
    if stats["claimed_coverage_rate"] is not None:
        _rate_claim_findings(stats, blocks, reviews)


def _rate_claim_findings(stats, blocks, reviews):
    claimed = stats["claimed_coverage_rate"]
    label = stats["claimed_label"]
    # No label supplied: the field name itself
    # promises the coverage share.
    normalised = _normalise_key(label) if label else "coverage_share"
    if normalised not in CLAIM_LABELS:
        reviews.append("unlabelled_headline: headline "
            "%.4f carries label %r the receipt cannot "
            "check" % (claimed, label))
        return
    promised = CLAIM_LABELS[normalised]
    measured = stats.get(promised)
    if (normalised in _GENERIC_LABELS
            and _matches(claimed, measured)
            and stats["unprocessed_count"] > 0):
        blocks.append("generic_headline_over_unprocessed_tail: "
            "generic headline %.4f labelled %r matches "
            "coverage share %.4f while %d alert(s) sit "
            "unprocessed" % (claimed, label, measured,
               stats["unprocessed_count"]))
        return
    if measured is None:
        blocks.append("headline_without_measurement: "
            "headline %.4f labelled %r promises %s, "
            "which the supplied rows do not measure"
            % (claimed, label, promised))
        return
    if abs(claimed - measured) > MAX_CLAIM_GAP + BAR_EPSILON:
        blocks.append("headline_mismatch: headline %.4f "
            "labelled %r does not match recomputed %s "
            "%.4f" % (claimed, label, promised, measured))


@dataclass
class UnprocessedTailReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK over
    the whole case. blocks and reviews are
    named findings with the counts and
    denominators behind them. stats carries
    every recomputed quantity.
    """

    name: str
    verdict: str
    synthetic: bool
    stats: dict
    blocks: list = field(default_factory=list)
    reviews: list = field(default_factory=list)

    def to_dict(self):
        return {"name": self.name, "verdict": self.verdict,
            "synthetic": self.synthetic,
            "stats": self.stats, "blocks": list(self.blocks),
            "reviews": list(self.reviews),
            "prior_art": [dict(entry)
                for entry in PRIOR_ART_REGISTRY],}

    def __getitem__(self, key):
        return self.to_dict()[key]


def audit_unprocessed_tail(run, name=None):
    """Audit one supplied unprocessed-tail case.

    Accepts an UnprocessedTailRun, a run dict
    (nested or flat budget/summary), or a bare
    list of alert rows. Verdict is BLOCK when
    any finding blocks, else REVIEW when any
    finding reviews, else READY.
    """
    run = _as_run(run, name=name)
    stats = _case_stats(run)
    blocks = []
    reviews = _structural_findings(stats)
    _claim_findings(stats, blocks, reviews)
    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    stats["auditor_bars"] = {"max_claim_gap": MAX_CLAIM_GAP,
        "note": "auditor bars, not paper findings",}
    stats["denominators"] = dict(RATE_DENOMINATORS)
    return UnprocessedTailReceipt(name=run.name, verdict=verdict,
        synthetic=run.synthetic, stats=stats,
        blocks=blocks, reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_unprocessed_tail


def tail_breakdown(run):
    """Per-group recomputed tail quantities."""
    stats = audit_unprocessed_tail(run).stats
    keys = ("total_alerts", "processed_count",
        "unprocessed_count", "coverage_share",
        "unprocessed_share", "labeled_count",
        "unlabeled_count", "true_incident_count",
        "true_incidents_processed",
        "true_incidents_abandoned",
        "abandoned_share_of_labeled_true_incidents",
        "unlabeled_unprocessed_count",
        "budget_alerts", "budget_minutes",
        "binding_budget", "budget_status",
        "over_budget", "minutes_spent_on_processed",
        "additional_alerts_needed_to_clear_tail",
        "additional_minutes_needed_to_clear_tail",
        "priority_inversion_count",
        "priority_order_respected")
    return dict((key, stats[key]) for key in keys)


def summary(receipt):
    """One-line plain summary of the case."""
    stats = receipt.stats
    lines = ["%s: %s (synthetic=%s)" % (
        receipt.name, receipt.verdict, receipt.synthetic)]
    lines.append("alerts %d processed %d unprocessed %d "
        "coverage %s abandoned-true %d unlabeled-tail %d "
        "budget-status %s" % (
            stats["total_alerts"], stats["processed_count"],
            stats["unprocessed_count"],
            _fmt(stats["coverage_share"]),
            stats["true_incidents_abandoned"],
            stats["unlabeled_unprocessed_count"],
            stats["budget_status"]))
    return "\n".join(lines)


def _alert(alert_id, disposition, **kwargs):
    """Deterministic synthetic supplied alert."""
    defaults = {"priority_rank": None,
        "priority_score": None,
        "is_true_incident": False,
        "triage_minutes": 10}
    defaults.update(kwargs)
    return AlertRow(alert_id=alert_id,
        disposition=disposition, **defaults)


def _series(prefix, count, disposition, **kwargs):
    return [_alert("%s%d" % (prefix, index + 1), disposition,
        **kwargs) for index in range(count)]


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, alerts, budget=None, claims=None):
    return UnprocessedTailRun(name=name, alerts=alerts,
        budget=BudgetRow(budget_alerts=10)
        if budget is None else budget,
        summary=_claims() if claims is None else claims,
        synthetic=True)


def reference_scenarios():
    """Synthetic reference scenarios.

    Each entry is one supplied case with
    round numbers. Tests pin the verdict and
    headline numbers of every scenario.
    Labelled synthetic; not measurements of
    any SOC, tool, or dataset.
    """
    clean_alerts = (
        [_alert("a1", "processed", is_true_incident=True),
         _alert("a2", "processed", is_true_incident=True)]
        + _series("b", 8, "processed"))
    tail_alerts = (
        _series("p", 7, "processed")
        + _series("t", 3, "unprocessed"))
    abandoned_alerts = (
        [_alert("p1", "processed", is_true_incident=True)]
        + [_alert("q%d" % (index + 1), "processed")
           for index in range(5)]
        + [_alert("t1", "unprocessed", is_true_incident=True),
           _alert("t2", "unprocessed", is_true_incident=True)]
        + _series("u", 2, "unprocessed"))
    unlabeled_alerts = (
        _series("p", 8, "processed")
        + _series("t", 2, "unprocessed",
            is_true_incident=None))
    inversion_alerts = [
        _alert("t1", "unprocessed", priority_rank=1,
            is_true_incident=True),
        _alert("p1", "processed", priority_rank=9),
        _alert("p2", "processed", priority_rank=10),
        _alert("t2", "unprocessed", priority_rank=2)]
    return [
        _scenario("clean_full_coverage_ready", clean_alerts,
            budget=BudgetRow(budget_alerts=10,
                budget_minutes=100),
            claims=_claims(
                claims_all_alerts_investigated=True,
                claims_no_true_incidents_missed=True,
                claimed_coverage_rate=1.0,
                claimed_label="coverage_share")),
        _scenario("unprocessed_tail_review", tail_alerts,
            budget=BudgetRow(budget_alerts=7)),
        _scenario("abandoned_true_incidents_claims_block",
            abandoned_alerts,
            budget=BudgetRow(budget_alerts=6),
            claims=_claims(
                claims_all_alerts_investigated=True,
                claims_no_true_incidents_missed=True)),
        _scenario("unlabeled_tail_review", unlabeled_alerts,
            budget=BudgetRow(budget_alerts=8)),
        _scenario("claimed_coverage_rate_mismatch_blocks",
            tail_alerts,
            budget=BudgetRow(budget_alerts=7),
            claims=_claims(claimed_coverage_rate=0.9,
                claimed_label="coverage_share")),
        _scenario("claimed_coverage_within_tolerance_ready",
            clean_alerts,
            budget=BudgetRow(budget_alerts=10,
                budget_minutes=100),
            claims=_claims(
                claims_all_alerts_investigated=True,
                claims_no_true_incidents_missed=True,
                claimed_coverage_rate=0.996,
                claimed_label="coverage_share")),
        _scenario("priority_inversion_review",
            inversion_alerts,
            budget=BudgetRow(budget_alerts=2)),
        _scenario("over_budget_processing_review",
            _series("p", 10, "processed"),
            budget=BudgetRow(budget_alerts=5)),
        _scenario("minutes_budget_tail_review", tail_alerts,
            budget=BudgetRow(budget_minutes=70)),
        _scenario("both_budgets_minutes_binds_review",
            _series("p", 10, "processed"),
            budget=BudgetRow(budget_alerts=20,
                budget_minutes=50)),
        _scenario("empty_window_ready", [],
            budget=BudgetRow(budget_alerts=0,
                budget_minutes=0),
            claims=_claims(
                claims_all_alerts_investigated=True,
                claims_no_true_incidents_missed=True)),
        _scenario("no_budget_declared_review", clean_alerts,
            budget=BudgetRow(),
            claims=_claims(
                claims_all_alerts_investigated=True,
                claims_no_true_incidents_missed=True)),
        _scenario("generic_headline_over_unprocessed_tail",
            tail_alerts,
            budget=BudgetRow(budget_alerts=7),
            claims=_claims(claimed_coverage_rate=0.7,
                claimed_label="overall")),
        _scenario("headline_without_measurement_blocks", [],
            budget=BudgetRow(budget_alerts=0),
            claims=_claims(claimed_coverage_rate=1.0,
                claimed_label="coverage_share")),
        _scenario("no_labeled_true_incidents_review",
            tail_alerts,
            budget=BudgetRow(budget_alerts=7),
            claims=_claims(
                claims_no_true_incidents_missed=True)),
    ]


# Family-style alias.
reference_runs = reference_scenarios


def labeled_rows(date="2027-01-01"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying
    the verdict and the recomputed quantities
    the receipt computed. Synthetic
    throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_unprocessed_tail(run)
        stats = receipt.stats
        rows.append({"module": "unprocessed_tail_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_alerts": stats["total_alerts"],
            "processed_count": stats["processed_count"],
            "unprocessed_count": stats["unprocessed_count"],
            "coverage_share": stats["coverage_share"],
            "unprocessed_share": stats["unprocessed_share"],
            "labeled_count": stats["labeled_count"],
            "unlabeled_count": stats["unlabeled_count"],
            "true_incident_count":
                stats["true_incident_count"],
            "true_incidents_processed":
                stats["true_incidents_processed"],
            "true_incidents_abandoned":
                stats["true_incidents_abandoned"],
            "abandoned_share_of_labeled_true_incidents":
                stats["abandoned_share_of_labeled_true_incidents"],
            "unlabeled_unprocessed_count":
                stats["unlabeled_unprocessed_count"],
            "budget_alerts": stats["budget_alerts"],
            "budget_minutes": stats["budget_minutes"],
            "binding_budget": stats["binding_budget"],
            "budget_status": stats["budget_status"],
            "over_budget": stats["over_budget"],
            "minutes_spent_on_processed":
                stats["minutes_spent_on_processed"],
            "additional_alerts_needed_to_clear_tail":
                stats["additional_alerts_needed_to_clear_tail"],
            "additional_minutes_needed_to_clear_tail":
                stats["additional_minutes_needed_to_clear_tail"],
            "priority_inversion_count":
                stats["priority_inversion_count"],
            "blocks": receipt.blocks, "reviews": receipt.reviews,
            "date": date,})
    return rows


__all__ = ["AlertRow", "BudgetRow", "SummaryRow",
    "UnprocessedTailRun", "UnprocessedTailReceipt",
    "audit_unprocessed_tail", "audit_run",
    "tail_breakdown", "summary",
    "reference_scenarios", "reference_runs",
    "labeled_rows", "RATE_DENOMINATORS",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS",
    "MAX_CLAIM_GAP",]
