"""Tradeoff expiry receipt.

Prior art, credited, not claimed.
Risk-acceptance expiry itself is established
practice and is not claimed here. Aravo,
"From Risk to Trust" (December 8, 2026,
PRNewswire via Webull), reported that 85%
knowingly made a risk tradeoff, 19%
onboarded or renewed before full due
diligence, 31% had AI-related third-party
incidents in the past 12 months, 46% had an
AI policy fully enforced, and 17% of policy
holders had no verification process. Aravo
guidance dated December 17, 2026 prescribes
an owner, an expiry, and a next step for a
risk acceptance. SecurEnds owns its
risk-acceptance workflow. SecPortal owns its
exception management with owner, rationale,
expiry, and review cadence. Principles of
Digital Trust item RSK-OWN-03 and the
trussed.ai risk-acceptance memo template
also cover this ground. None of those
reports, workflows, templates, or numbers is
claimed here, and no Aravo number enters
this receipt's math. The percentages above
are benchmark anchors credited to Aravo,
never findings of this module.

The unclaimed slice built here is the open,
deterministic auditor receipt over supplied
tradeoff rows only, recomputed as of a
declared as_of date. Each row is one risk
acceptance: vendor, acceptance id, owner,
accepted and expiry dates, status, whether
diligence is complete and when it completed,
when the vendor onboarded, which reopen
triggers fired, whether the acceptance was
reopened, and whether it was renewed with a
new acceptance row behind the renewal. The
receipt recomputes expired-but-still-active
acceptances and their overdue days, reopen
triggers fired but not acted on (vendor
added AI, AI incident, diligence still
incomplete past expiry, compensating control
lapsed), and the onboarded-before-diligence
share on a named denominator: rows whose
onboarding timing against diligence is known
from the supplied dates.

Headline checks block by name: an "all
vendors fully diligenced" claim signed while
any acceptance is expired, an "AI policy
enforced" claim signed while a fired
AI-change trigger sits unreopened, and a
renewal signed on an expired tradeoff
without a new acceptance row. A claimed
headline rate is checked against the
recomputed quantity its label promises.
Undefined quantities are None, never zero
and never guessed: the
onboarded-before-diligence share with no
row of known timing is None, and the mean
overdue days with no expired active
acceptance is None.

Scope: a deterministic auditor over supplied
rows. It judges expiry, triggers, the
denominators, and the headline, not whether
the underlying tradeoff was wise: an honest
acceptance inside its expiry with diligence
complete can sign READY, and a portfolio
with one expired acceptance cannot sign an
all-diligenced headline. The expiry warning
window and the claim-matching tolerance are
auditor bars set here, not findings from the
credited work. The reference scenarios are
deterministic synthetic stub rows with round
counts, labelled synthetic. They are not
measurements of any vendor, product, or
portfolio.
"""

import datetime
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
# An active acceptance expiring within this
# many days after as_of reviews, so the
# renewal or closure is planned before the
# expiry lands, not after.
EXPIRY_WARNING_DAYS = 30

# Supplied acceptance statuses. "expired" is
# not a status here: expiry is recomputed
# from expires_on against as_of, never taken
# on trust from the row.
STATUSES = ("active", "closed", "renewed", "reopened")

# Reopen triggers the receipt recomputes. The
# first, second, and fourth are supplied as
# booleans on the row; the third is derived
# from expiry and diligence, so it cannot be
# supplied away.
TRIGGERS = ("vendor_added_ai", "ai_incident",
    "diligence_incomplete_past_expiry",
    "compensating_control_lapsed")
_SUPPLIED_TRIGGERS = ("vendor_added_ai", "ai_incident",
    "compensating_control_lapsed")
# Triggers that mean the vendor's AI posture
# changed; these are the ones an "AI policy
# enforced" headline answers for.
AI_TRIGGERS = ("vendor_added_ai", "ai_incident")

# Claimed headline labels the receipt can
# check, normalised, mapped to the quantity
# each label promises. Generic success labels
# promise a clean portfolio, so a generic
# headline that matches the diligence share
# while expired acceptances or unreopened
# triggers sit open blocks.
CLAIM_LABELS = {
    "onboarded_before_diligence_share":
        "onboarded_before_diligence_share",
    "onboarded_before_diligence":
        "onboarded_before_diligence_share",
    "expired_but_still_active_share":
        "expired_but_still_active_share",
    "expired_active_share": "expired_but_still_active_share",
    "unreopened_trigger_share": "unreopened_trigger_share",
    "diligence_complete_share": "diligence_complete_share",
    "renewal_without_new_acceptance_share":
        "renewal_without_new_acceptance_share",
    "reopened_share": "reopened_share",
    "success": "diligence_complete_share",
    "overall": "diligence_complete_share",
    "headline": "diligence_complete_share",}
_GENERIC_LABELS = ("success", "overall", "headline")

# Denominators, stated once so every rate in
# the receipt can be re-checked by hand.
RATE_DENOMINATORS = {
    "expired_but_still_active_share":
        "expired rows still status active / rows "
        "with status active; None with no active rows",
    "expired_share": "expired non-closed rows / "
        "non-closed rows; None with no non-closed rows",
    "diligence_complete_share": "rows with diligence "
        "complete / all supplied tradeoff rows; None "
        "with no rows",
    "onboarded_before_diligence_share":
        "rows onboarded before diligence completed / "
        "rows whose onboarding timing against "
        "diligence is known from supplied dates; "
        "None when no row's timing is known",
    "unreopened_trigger_share": "non-closed rows with "
        "at least one fired trigger not reopened / "
        "non-closed rows; None with no non-closed rows",
    "trigger_fired_share": "non-closed rows with at "
        "least one fired trigger / non-closed rows",
    "renewal_without_new_acceptance_share":
        "renewed expired rows with no new acceptance "
        "row / renewed rows; None with no renewed rows",
    "reopened_share": "rows reopened / non-closed rows "
        "with at least one fired trigger; None when "
        "no trigger fired",
    "owner_coverage_share": "active rows naming an "
        "owner / active rows; None with no active rows",
    "next_step_coverage_share": "active rows naming a "
        "next step / active rows; None with no active "
        "rows",
    "mean_overdue_days": "total overdue days over "
        "expired-but-still-active rows / that count; "
        "None when that count is zero",
    "max_overdue_days": "largest overdue days among "
        "expired-but-still-active rows; None when "
        "there are none",}

PRIOR_ART_REGISTRY = (
    {"name": "Aravo From Risk to Trust",
        "source": "PRNewswire via Webull",
        "date": "2026-12-08",
        "owns": ("third-party risk tradeoff survey: 85% "
            "knowingly made a risk tradeoff, 19% "
            "onboarded or renewed before full due "
            "diligence, 31% AI-related third-party "
            "incidents in the past 12 months, 46% AI "
            "policy fully enforced, 17% of policy "
            "holders with no verification process"),
        "not_claimed": ("the report and every number in "
            "it; no Aravo figure enters this receipt's "
            "math"),},
    {"name": "Aravo risk-acceptance guidance",
        "source": "Aravo guidance",
        "date": "2026-12-17",
        "owns": ("guidance prescribing an owner, an "
            "expiry, and a next step for a risk "
            "acceptance"),
        "not_claimed": ("the guidance; owner, expiry, "
            "and next step as acceptance fields are "
            "established practice"),},
    {"name": "SecurEnds risk-acceptance workflow",
        "source": "SecurEnds product",
        "date": "checked 2026-12-30",
        "owns": "risk-acceptance workflow",
        "not_claimed": ("the workflow and its method; "
            "no figure from it enters this receipt"),},
    {"name": "SecPortal exception management",
        "source": "SecPortal product",
        "date": "checked 2026-12-30",
        "owns": ("exception management with owner, "
            "rationale, expiry, and review cadence"),
        "not_claimed": ("the product and its method; "
            "no figure from it enters this receipt"),},
    {"name": "Principles of Digital Trust RSK-OWN-03",
        "source": "Principles of Digital Trust",
        "date": "checked 2026-12-30",
        "owns": "risk-ownership item RSK-OWN-03",
        "not_claimed": ("the item and its text; no "
            "figure from it enters this receipt"),},
    {"name": "trussed.ai risk-acceptance memo template",
        "source": "trussed.ai",
        "date": "checked 2026-12-30",
        "owns": "risk-acceptance memo template",
        "not_claimed": ("the template; no figure from "
            "it enters this receipt"),},)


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


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _normalise_key(value):
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _parse_date(label, value):
    """Strict YYYY-MM-DD to datetime.date."""
    text = _check_id(label, value)
    try:
        parsed = datetime.datetime.strptime(
            text, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(
            "%s must be a YYYY-MM-DD date" % label)
    if parsed.isoformat() != text:
        raise ValueError(
            "%s must be a YYYY-MM-DD date" % label)
    return parsed


def _check_date(label, value):
    _parse_date(label, value)
    return value


def _check_optional_date(label, value):
    if value is None:
        return None
    return _check_date(label, value)


@dataclass
class TradeoffRow(object):
    """One supplied risk acceptance.

    Dates are ISO YYYY-MM-DD strings. status
    is active, closed, renewed, or reopened;
    expiry itself is recomputed against the
    run's as_of, never supplied. owner and
    next_step may be None, which the receipt
    reviews on active rows rather than
    rejecting the row. diligence_completed_on
    and onboarded_on may be None; the
    onboarded-before-diligence timing is then
    known only when diligence is still
    incomplete. vendor_added_ai, ai_incident,
    and compensating_control_lapsed are the
    supplied reopen triggers; the fourth
    trigger, diligence incomplete past expiry,
    is derived. reopened says a fired trigger
    was acted on. renewed says the tradeoff
    was renewed, and has_new_acceptance says a
    new acceptance row stands behind that
    renewal.
    """

    vendor: str
    acceptance_id: str
    accepted_on: str
    expires_on: str
    owner: object = None
    next_step: object = None
    status: object = "active"
    diligence_complete: object = False
    diligence_completed_on: object = None
    onboarded_on: object = None
    vendor_added_ai: object = False
    ai_incident: object = False
    compensating_control_lapsed: object = False
    reopened: object = False
    renewed: object = False
    has_new_acceptance: object = False

    def __post_init__(self):
        self.vendor = _check_id("vendor", self.vendor)
        self.acceptance_id = _check_id(
            "acceptance_id", self.acceptance_id)
        self.accepted_on = _check_date(
            "accepted_on", self.accepted_on)
        self.expires_on = _check_date(
            "expires_on", self.expires_on)
        if _parse_date("expires_on", self.expires_on) < \
                _parse_date("accepted_on", self.accepted_on):
            raise ValueError(
                "expires_on must not precede accepted_on")
        self.owner = _check_optional_id("owner", self.owner)
        self.next_step = _check_optional_id(
            "next_step", self.next_step)
        status = _normalise_key(_check_id("status", self.status))
        if status not in STATUSES:
            raise ValueError("status must be one of %s"
                % (", ".join(STATUSES)))
        self.status = status
        self.diligence_complete = _check_bool(
            "diligence_complete", self.diligence_complete)
        self.diligence_completed_on = _check_optional_date(
            "diligence_completed_on",
            self.diligence_completed_on)
        if (self.diligence_completed_on is not None
                and not self.diligence_complete):
            raise ValueError(
                "diligence_completed_on supplied while "
                "diligence_complete is False")
        self.onboarded_on = _check_optional_date(
            "onboarded_on", self.onboarded_on)
        for name in _SUPPLIED_TRIGGERS + (
                "reopened", "renewed", "has_new_acceptance"):
            setattr(self, name, _check_bool(name, getattr(self, name)))


def _as_tradeoff_row(row):
    if isinstance(row, TradeoffRow):
        return row
    if isinstance(row, dict):
        row = dict(row)
        triggers = row.pop("triggers", None)
        if triggers is not None:
            for trigger in triggers:
                name = _normalise_key(
                    _check_id("trigger", trigger))
                if name not in TRIGGERS:
                    raise ValueError(
                        "trigger must be one of %s"
                        % (", ".join(TRIGGERS)))
                if name not in _SUPPLIED_TRIGGERS:
                    raise ValueError(
                        "trigger %r is derived from expiry "
                        "and diligence and cannot be "
                        "supplied" % name)
                row[name] = True
        return TradeoffRow(**row)
    raise ValueError("tradeoff row must be a TradeoffRow or dict")


@dataclass
class SummaryRow(object):
    """The run-level claims as presented.

    claims_all_fully_diligenced and
    claims_ai_policy_enforced are the headline
    claims. claimed_rate and claimed_label are
    a claimed headline number and what it
    promises.
    """

    portfolio: str = "portfolio"
    claims_all_fully_diligenced: object = False
    claims_ai_policy_enforced: object = False
    claimed_rate: object = None
    claimed_label: object = None

    def __post_init__(self):
        self.portfolio = _check_id("portfolio", self.portfolio)
        self.claims_all_fully_diligenced = _check_bool(
            "claims_all_fully_diligenced",
            self.claims_all_fully_diligenced)
        self.claims_ai_policy_enforced = _check_bool(
            "claims_ai_policy_enforced",
            self.claims_ai_policy_enforced)
        self.claimed_rate = _check_optional_number(
            "claimed_rate", self.claimed_rate)
        self.claimed_label = _check_optional_id(
            "claimed_label", self.claimed_label)


def _as_summary(row):
    if isinstance(row, SummaryRow):
        return row
    if isinstance(row, dict):
        return SummaryRow(**row)
    raise ValueError("summary row must be a SummaryRow or dict")


@dataclass
class TradeoffExpiryRun(object):
    """One supplied tradeoff portfolio.

    as_of is the declared date every expiry,
    overdue-day, and trigger quantity is
    recomputed against. summary may be one
    SummaryRow, a list of them, or None when
    no headline was presented.
    """

    name: str = "tradeoff_expiry_run"
    as_of: str = "2026-12-30"
    tradeoff_rows: object = None
    summary: object = None
    synthetic: object = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        self.as_of = _check_date("as_of", self.as_of)
        self.tradeoff_rows = [_as_tradeoff_row(row)
            for row in (self.tradeoff_rows or [])]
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


def _as_run(run, as_of=None, name=None):
    if isinstance(run, TradeoffExpiryRun):
        result = run
    elif isinstance(run, dict):
        result = TradeoffExpiryRun(**run)
    elif isinstance(run, (list, tuple)):
        result = TradeoffExpiryRun(tradeoff_rows=list(run))
    else:
        raise ValueError(
            "run must be a TradeoffExpiryRun, dict, or list")
    if as_of is not None or name is not None:
        result = TradeoffExpiryRun(
            name=name if name is not None else result.name,
            as_of=as_of if as_of is not None else result.as_of,
            tradeoff_rows=result.tradeoff_rows,
            summary=result.summary_rows,
            synthetic=result.synthetic)
    return result


def _ratio(numerator, denominator):
    if denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _onboarded_before_diligence(row):
    """True, False, or None when timing is unknown.

    Known when the vendor onboarded and either
    diligence is still incomplete (onboarding
    necessarily preceded completion) or the
    completion date is supplied to compare.
    Diligence complete with no completion date
    leaves the order unknown, not clean.
    """
    if row.onboarded_on is None:
        return None
    if not row.diligence_complete:
        return True
    if row.diligence_completed_on is None:
        return None
    return _parse_date("onboarded_on", row.onboarded_on) < \
        _parse_date("diligence_completed_on",
            row.diligence_completed_on)


def _row_stats(row, as_of):
    expires = _parse_date("expires_on", row.expires_on)
    accepted = _parse_date("accepted_on", row.accepted_on)
    days_past = (as_of - expires).days
    is_expired = days_past > 0
    non_closed = row.status != "closed"
    expired_active = row.status == "active" and is_expired
    reopened = row.reopened or row.status == "reopened"
    renewed = row.renewed or row.status == "renewed"
    triggers = []
    for name in _SUPPLIED_TRIGGERS:
        if getattr(row, name):
            triggers.append(name)
    if non_closed and is_expired and not row.diligence_complete:
        triggers.append("diligence_incomplete_past_expiry")
    triggers = [name for name in TRIGGERS if name in triggers]
    # A closed acceptance owes no reopening,
    # and a reopened one has acted; in both
    # cases nothing sits unreopened.
    unreopened = ([] if (reopened or not non_closed)
        else list(triggers))
    onboarded_before = _onboarded_before_diligence(row)
    return {
        "vendor": row.vendor,
        "acceptance_id": row.acceptance_id,
        "owner": row.owner,
        "next_step": row.next_step,
        "status": row.status,
        "accepted_on": row.accepted_on,
        "expires_on": row.expires_on,
        "diligence_complete": row.diligence_complete,
        "diligence_completed_on": row.diligence_completed_on,
        "onboarded_on": row.onboarded_on,
        "is_expired": is_expired,
        "days_past_expiry": max(0, days_past),
        "days_until_expiry": (expires - as_of).days,
        "expired_but_still_active": expired_active,
        "overdue_days": days_past if expired_active else 0,
        "triggers_fired": triggers,
        "unreopened_triggers": unreopened,
        "unreopened_ai_triggers": [name for name in unreopened
            if name in AI_TRIGGERS],
        "reopened": reopened,
        "renewed": renewed,
        "has_new_acceptance": row.has_new_acceptance,
        "renewal_on_expired_without_new_acceptance": bool(
            non_closed and renewed and is_expired
            and not row.has_new_acceptance),
        "onboarded_before_diligence": onboarded_before,
        "accepted_after_as_of": accepted > as_of,
        "onboarded_after_as_of": bool(
            row.onboarded_on is not None
            and _parse_date("onboarded_on", row.onboarded_on)
            > as_of),
    }


def _portfolio_stats(run, row_stats_list):
    rows = row_stats_list
    active = [s for s in rows if s["status"] == "active"]
    non_closed = [s for s in rows if s["status"] != "closed"]
    expired_active = [s for s in rows
        if s["expired_but_still_active"]]
    expired_non_closed = [s for s in non_closed if s["is_expired"]]
    known_timing = [s for s in rows
        if s["onboarded_before_diligence"] is not None]
    onboarded_before = [s for s in known_timing
        if s["onboarded_before_diligence"]]
    trigger_rows = [s for s in non_closed if s["triggers_fired"]]
    unreopened_rows = [s for s in non_closed
        if s["unreopened_triggers"]]
    renewed = [s for s in rows if s["renewed"]]
    renewal_bad = [s for s in rows
        if s["renewal_on_expired_without_new_acceptance"]]
    total_overdue = sum(s["overdue_days"] for s in expired_active)
    trigger_counts = {}
    unreopened_counts = {}
    for name in TRIGGERS:
        trigger_counts[name] = len(
            [s for s in non_closed if name in s["triggers_fired"]])
        unreopened_counts[name] = len(
            [s for s in non_closed
             if name in s["unreopened_triggers"]])
    vendors = {}
    for stats in rows:
        entry = vendors.setdefault(stats["vendor"], {
            "row_count": 0, "expired_but_still_active_count": 0,
            "unreopened_trigger_row_count": 0,
            "onboarded_before_diligence_count": 0,
            "acceptance_ids": []})
        entry["row_count"] += 1
        entry["acceptance_ids"].append(stats["acceptance_id"])
        if stats["expired_but_still_active"]:
            entry["expired_but_still_active_count"] += 1
        if stats["unreopened_triggers"]:
            entry["unreopened_trigger_row_count"] += 1
        if stats["onboarded_before_diligence"]:
            entry["onboarded_before_diligence_count"] += 1
    summary_row = run.summary
    return {
        "as_of": run.as_of,
        "row_count": len(rows),
        "vendor_count": len(vendors),
        "active_count": len(active),
        "closed_count": len(rows) - len(non_closed),
        "non_closed_count": len(non_closed),
        "renewed_count": len(renewed),
        "reopened_count": len([s for s in rows if s["reopened"]]),
        "expired_but_still_active_count": len(expired_active),
        "expired_but_still_active_share": _ratio(
            len(expired_active), len(active)),
        "expired_count": len(expired_non_closed),
        "expired_share": _ratio(
            len(expired_non_closed), len(non_closed)),
        "total_overdue_days": total_overdue,
        "mean_overdue_days": _ratio(
            total_overdue, len(expired_active)),
        "max_overdue_days": (max(s["overdue_days"]
            for s in expired_active) if expired_active else None),
        "diligence_complete_count": len(
            [s for s in rows if s["diligence_complete"]]),
        "diligence_complete_share": _ratio(
            len([s for s in rows if s["diligence_complete"]]),
            len(rows)),
        "onboarded_before_diligence_count": len(onboarded_before),
        "onboarded_timing_known_count": len(known_timing),
        "onboarded_before_diligence_share": _ratio(
            len(onboarded_before), len(known_timing)),
        "trigger_fired_row_count": len(trigger_rows),
        "trigger_fired_share": _ratio(
            len(trigger_rows), len(non_closed)),
        "unreopened_trigger_row_count": len(unreopened_rows),
        "unreopened_trigger_share": _ratio(
            len(unreopened_rows), len(non_closed)),
        "trigger_counts": trigger_counts,
        "unreopened_trigger_counts": unreopened_counts,
        "reopened_share": _ratio(
            len([s for s in trigger_rows if s["reopened"]]),
            len(trigger_rows)),
        "renewal_without_new_acceptance_count": len(renewal_bad),
        "renewal_without_new_acceptance_share": _ratio(
            len(renewal_bad), len(renewed)),
        "owner_coverage_share": _ratio(
            len([s for s in active if s["owner"] is not None]),
            len(active)),
        "next_step_coverage_share": _ratio(
            len([s for s in active if s["next_step"] is not None]),
            len(active)),
        "vendors": vendors,
        "claims_all_fully_diligenced": bool(
            summary_row and summary_row.claims_all_fully_diligenced),
        "claims_ai_policy_enforced": bool(
            summary_row and summary_row.claims_ai_policy_enforced),
        "claimed_rate": (summary_row.claimed_rate
            if summary_row else None),
        "claimed_label": (summary_row.claimed_label
            if summary_row else None),
        "summary_count": len(run.summary_rows),
    }


def _matches(claimed, value):
    return (value is not None
        and abs(claimed - value) <= MAX_CLAIM_GAP + BAR_EPSILON)


def _fmt(value):
    if value is None:
        return "undeclared"
    return "%.4f" % value if isinstance(value, float) else str(value)


def _row_findings(stats, as_of_text):
    blocks = []
    reviews = []
    label = "vendor %r acceptance %r" % (
        stats["vendor"], stats["acceptance_id"])
    if stats["expired_but_still_active"]:
        blocks.append("expired_but_still_active: %s expired "
            "on %s and is still active as of %s, %d "
            "overdue days" % (label, stats["expires_on"],
               as_of_text, stats["overdue_days"]))
    for trigger in stats["unreopened_triggers"]:
        blocks.append("unreopened_%s_trigger: %s trigger "
            "%s fired and the acceptance was not "
            "reopened" % (trigger, label, trigger))
    if stats["renewal_on_expired_without_new_acceptance"]:
        blocks.append(
            "renewal_on_expired_tradeoff_without_new_"
            "acceptance: %s was renewed on a tradeoff "
            "expired %s with no new acceptance row"
            % (label, stats["expires_on"]))
    if stats["status"] == "active":
        if (not stats["is_expired"]
                and stats["days_until_expiry"]
                <= EXPIRY_WARNING_DAYS):
            reviews.append("expiring_soon: %s expires on "
                "%s, %d days after as_of %s, inside the "
                "%d-day warning window" % (label,
                   stats["expires_on"],
                   stats["days_until_expiry"], as_of_text,
                   EXPIRY_WARNING_DAYS))
        if stats["owner"] is None:
            reviews.append("missing_owner: %s is active "
                "with no owner named" % label)
        if stats["next_step"] is None:
            reviews.append("missing_next_step: %s is "
                "active with no next step named" % label)
        if not stats["diligence_complete"] \
                and not stats["is_expired"]:
            reviews.append(
                "diligence_incomplete_active_acceptance: "
                "%s is active with diligence incomplete "
                "before its %s expiry"
                % (label, stats["expires_on"]))
    if stats["onboarded_before_diligence"]:
        if stats["diligence_complete"]:
            reviews.append("onboarded_before_diligence: "
                "%s onboarded on %s before diligence "
                "completed on %s" % (label,
                   stats["onboarded_on"],
                   stats["diligence_completed_on"]))
        elif stats["status"] != "closed" \
                and not stats["is_expired"]:
            reviews.append("onboarded_before_diligence: "
                "%s onboarded on %s with diligence "
                "still incomplete" % (label,
                   stats["onboarded_on"]))
    if (stats["onboarded_on"] is not None
            and stats["onboarded_before_diligence"] is None
            and stats["status"] != "closed"):
        reviews.append("onboarded_timing_unknown: %s "
            "onboarded on %s with diligence complete "
            "but no completion date supplied, so the "
            "order is unknown, not clean"
            % (label, stats["onboarded_on"]))
    if stats["reopened"] and not stats["triggers_fired"]:
        reviews.append("reopened_without_trigger: %s is "
            "marked reopened with no trigger fired"
            % label)
    if stats["has_new_acceptance"] and not stats["renewed"]:
        reviews.append("new_acceptance_without_renewal: "
            "%s carries a new acceptance row but is "
            "not marked renewed" % label)
    if stats["accepted_after_as_of"] \
            or stats["onboarded_after_as_of"]:
        reviews.append("future_dated_row: %s carries a "
            "date after as_of %s" % (label, as_of_text))
    return blocks, reviews


def _claim_findings(stats, blocks, reviews):
    if stats["summary_count"] == 0:
        reviews.append("no_claims_summary: no summary row "
            "supplied; headline claims are undeclared")
        return
    if stats["summary_count"] > 1:
        reviews.append("duplicate_claims_summary: %d "
            "summary rows supplied; the first is checked"
            % stats["summary_count"])
    if stats["claims_all_fully_diligenced"]:
        if stats["expired_count"]:
            blocks.append(
                "all_fully_diligenced_claim_over_expired_"
                "acceptance: headline claims all vendors "
                "fully diligenced while %d of %d "
                "non-closed acceptance(s) are expired "
                "as of %s" % (stats["expired_count"],
                   stats["non_closed_count"], stats["as_of"]))
        if stats["diligence_complete_count"] < stats["row_count"]:
            blocks.append(
                "all_fully_diligenced_claim_over_incomplete_"
                "diligence: headline claims all vendors "
                "fully diligenced while diligence is "
                "complete on %d of %d row(s)"
                % (stats["diligence_complete_count"],
                   stats["row_count"]))
    if stats["claims_ai_policy_enforced"]:
        ai_unreopened = sum(
            stats["unreopened_trigger_counts"][name]
            for name in AI_TRIGGERS)
        if ai_unreopened:
            blocks.append(
                "ai_policy_enforced_claim_over_unreopened_"
                "ai_trigger: headline claims AI policy "
                "enforced while %d fired AI-change "
                "trigger(s) sit unreopened" % ai_unreopened)
    if stats["claimed_rate"] is not None:
        _rate_claim_findings(stats, blocks, reviews)


def _rate_claim_findings(stats, blocks, reviews):
    claimed = stats["claimed_rate"]
    label = stats["claimed_label"]
    normalised = _normalise_key(label) if label else None
    if normalised is None or normalised not in CLAIM_LABELS:
        reviews.append("unlabelled_headline: headline "
            "%.4f carries label %r the receipt cannot "
            "check" % (claimed, label))
        return
    promised = CLAIM_LABELS[normalised]
    measured = stats.get(promised)
    if (normalised in _GENERIC_LABELS
            and _matches(claimed, measured)
            and (stats["expired_but_still_active_count"]
                or stats["unreopened_trigger_row_count"])):
        blocks.append("generic_headline_over_open_tradeoffs: "
            "generic headline %.4f labelled %r matches "
            "diligence complete share %.4f while %d "
            "acceptance(s) are expired-but-still-active "
            "and %d row(s) carry unreopened triggers"
            % (claimed, label, measured,
               stats["expired_but_still_active_count"],
               stats["unreopened_trigger_row_count"]))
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
class TradeoffExpiryReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK over
    the whole portfolio; row_verdicts carries
    the verdict per acceptance id. blocks and
    reviews are named findings with the counts
    and denominators behind them. stats
    carries every recomputed quantity.
    """

    name: str
    verdict: str
    synthetic: bool
    as_of: str
    stats: dict
    row_verdicts: dict = field(default_factory=dict)
    blocks: list = field(default_factory=list)
    reviews: list = field(default_factory=list)

    def to_dict(self):
        return {"name": self.name, "verdict": self.verdict,
            "synthetic": self.synthetic, "as_of": self.as_of,
            "row_verdicts": dict(self.row_verdicts),
            "stats": self.stats, "blocks": list(self.blocks),
            "reviews": list(self.reviews),
            "prior_art": [dict(entry)
                for entry in PRIOR_ART_REGISTRY],}

    def __getitem__(self, key):
        return self.to_dict()[key]


def audit_tradeoff_expiry(run, as_of=None, name=None):
    """Audit one supplied tradeoff portfolio.

    Accepts a TradeoffExpiryRun, a run dict,
    or a list of tradeoff rows. Verdict is
    BLOCK when any finding blocks, else REVIEW
    when any finding reviews, else READY. An
    empty portfolio blocks: there is nothing
    to sign.
    """
    run = _as_run(run, as_of=as_of, name=name)
    as_of_date = _parse_date("as_of", run.as_of)
    row_stats_list = [_row_stats(row, as_of_date)
        for row in run.tradeoff_rows]
    stats = _portfolio_stats(run, row_stats_list)

    blocks = []
    reviews = []
    row_verdicts = {}
    rows_by_id = {}
    seen_ids = set()
    duplicate_ids = []
    for row_stats in row_stats_list:
        acceptance_id = row_stats["acceptance_id"]
        if acceptance_id in seen_ids:
            duplicate_ids.append(acceptance_id)
        seen_ids.add(acceptance_id)
        if acceptance_id not in rows_by_id:
            rows_by_id[acceptance_id] = row_stats
    if not row_stats_list:
        blocks.append("empty_portfolio: no tradeoff rows "
            "supplied; there is nothing to sign")
    for acceptance_id in sorted(set(duplicate_ids)):
        blocks.append("duplicate_acceptance_id: acceptance "
            "%r supplied more than once" % acceptance_id)
    for row_stats in row_stats_list:
        row_blocks, row_reviews = _row_findings(
            row_stats, run.as_of)
        row_stats["blocks"] = row_blocks
        row_stats["reviews"] = row_reviews
        if row_blocks:
            verdict = "BLOCK"
        elif row_reviews:
            verdict = "REVIEW"
        else:
            verdict = "READY"
        row_stats["verdict"] = verdict
        # First row for an id carries the verdict
        # entry; duplicates block at run level.
        if row_stats["acceptance_id"] not in row_verdicts:
            row_verdicts[row_stats["acceptance_id"]] = verdict
        blocks.extend(row_blocks)
        reviews.extend(row_reviews)
    _claim_findings(stats, blocks, reviews)

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    stats["rows"] = rows_by_id
    stats["row_list"] = row_stats_list
    stats["duplicate_acceptance_ids"] = sorted(set(duplicate_ids))
    stats["auditor_bars"] = {"max_claim_gap": MAX_CLAIM_GAP,
        "expiry_warning_days": EXPIRY_WARNING_DAYS,
        "note": "auditor bars, not paper findings",}
    stats["denominators"] = dict(RATE_DENOMINATORS)
    return TradeoffExpiryReceipt(name=run.name, verdict=verdict,
        synthetic=run.synthetic, as_of=run.as_of, stats=stats,
        row_verdicts=row_verdicts, blocks=blocks,
        reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_tradeoff_expiry


def tradeoff_breakdown(run, as_of=None):
    """Per-acceptance recomputed quantities and verdicts."""
    return audit_tradeoff_expiry(
        run, as_of=as_of).stats["rows"]


def vendor_breakdown(run, as_of=None):
    """Per-vendor counts over the supplied rows."""
    return audit_tradeoff_expiry(
        run, as_of=as_of).stats["vendors"]


def summary(receipt):
    """One-line-per-vendor plain summary."""
    stats = receipt.stats
    lines = ["%s: %s as of %s (synthetic=%s)" % (
        receipt.name, receipt.verdict, receipt.as_of,
        receipt.synthetic)]
    lines.append("rows %d active %d expired-active %d "
        "overdue-days %d onboarded-before-diligence %s "
        "unreopened-trigger-rows %d" % (
            stats["row_count"], stats["active_count"],
            stats["expired_but_still_active_count"],
            stats["total_overdue_days"],
            _fmt(stats["onboarded_before_diligence_share"]),
            stats["unreopened_trigger_row_count"]))
    for vendor in sorted(stats["vendors"]):
        entry = stats["vendors"][vendor]
        lines.append("%s rows %d expired-active %d "
            "unreopened %d" % (vendor, entry["row_count"],
               entry["expired_but_still_active_count"],
               entry["unreopened_trigger_row_count"]))
    return "\n".join(lines)


def _clean_row(vendor, acceptance_id, **kwargs):
    """Deterministic synthetic clean acceptance."""
    defaults = {"owner": "owner_%s" % vendor,
        "next_step": "review diligence pack",
        "accepted_on": "2026-01-01",
        "expires_on": "2027-06-30",
        "diligence_complete": True,
        "diligence_completed_on": "2025-12-15",
        "onboarded_on": "2026-01-15"}
    defaults.update(kwargs)
    return TradeoffRow(vendor=vendor,
        acceptance_id=acceptance_id, **defaults)


def _clean_rows():
    return [_clean_row("vendor_%s" % letter,
        "acc_%s" % letter) for letter in "abcd"]


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, rows, claims=None):
    return TradeoffExpiryRun(name=name, as_of="2026-12-30",
        tradeoff_rows=rows,
        summary=_claims() if claims is None else claims,
        synthetic=True)


def reference_scenarios():
    """Synthetic reference scenarios.

    Each entry is one supplied portfolio with
    round counts, as of 2026-12-30. Tests pin
    the verdict and headline numbers of every
    scenario. Labelled synthetic; not
    measurements of any vendor or portfolio.
    """
    expired = _clean_rows()
    expired[0] = _clean_row("vendor_a", "acc_a",
        expires_on="2026-11-30")
    ai_trigger = _clean_rows()
    ai_trigger[1] = _clean_row("vendor_b", "acc_b",
        vendor_added_ai=True)
    onboarded = _clean_rows()
    onboarded[0] = _clean_row("vendor_a", "acc_a",
        onboarded_on="2025-12-01")
    diligence_past = _clean_rows()
    diligence_past[0] = _clean_row("vendor_a", "acc_a",
        expires_on="2026-12-01", diligence_complete=False,
        diligence_completed_on=None,
        onboarded_on="2026-01-15")
    control = _clean_rows()
    control[2] = _clean_row("vendor_c", "acc_c",
        compensating_control_lapsed=True)
    reopened = _clean_rows()
    reopened[1] = _clean_row("vendor_b", "acc_b",
        ai_incident=True, reopened=True)
    expiring = _clean_rows()
    expiring[3] = _clean_row("vendor_d", "acc_d",
        expires_on="2027-01-09")
    no_owner = _clean_rows()
    no_owner[0] = _clean_row("vendor_a", "acc_a",
        owner=None, next_step=None)
    incomplete = _clean_rows()
    incomplete[0] = _clean_row("vendor_a", "acc_a",
        diligence_complete=False,
        diligence_completed_on=None, onboarded_on=None)
    closed = _clean_rows()
    closed[0] = _clean_row("vendor_a", "acc_a",
        status="closed", expires_on="2026-11-30",
        vendor_added_ai=True)
    return [
        _scenario("clean_portfolio_ready", _clean_rows(),
            claims=_claims(
                claims_all_fully_diligenced=True,
                claims_ai_policy_enforced=True,
                claimed_rate=0.0,
                claimed_label="onboarded_before_diligence_share")),
        _scenario("expired_but_still_active_blocks", expired),
        _scenario(
            "all_fully_diligenced_claim_over_expired",
            list(expired),
            claims=_claims(claims_all_fully_diligenced=True)),
        _scenario("ai_policy_enforced_over_unreopened_ai_trigger",
            ai_trigger,
            claims=_claims(claims_ai_policy_enforced=True)),
        _scenario("renewal_on_expired_without_new_acceptance",
            [_clean_row("vendor_a", "acc_a", status="renewed",
                 expires_on="2026-11-30", renewed=True)]
            + _clean_rows()[1:]),
        _scenario("onboarded_before_diligence_review",
            onboarded),
        _scenario("diligence_incomplete_past_expiry_trigger",
            diligence_past),
        _scenario("compensating_control_lapsed_unreopened",
            control),
        _scenario("ai_incident_reopened_ready", reopened,
            claims=_claims(claims_ai_policy_enforced=True)),
        _scenario("expiring_soon_review", expiring),
        _scenario("missing_owner_and_next_step_review",
            no_owner),
        _scenario("claimed_expired_share_mismatch",
            _clean_rows(),
            claims=_claims(claimed_rate=0.5,
                claimed_label="expired_active_share")),
        _scenario("renewal_with_new_acceptance_ready",
            [_clean_row("vendor_a", "acc_a", status="renewed",
                 expires_on="2026-11-30", renewed=True,
                 has_new_acceptance=True)]
            + _clean_rows()[1:]),
        _scenario("closed_expired_row_ready", closed,
            claims=_claims(claims_all_fully_diligenced=True,
                claims_ai_policy_enforced=True)),
        _scenario("diligence_incomplete_not_yet_expired_review",
            incomplete),
    ]


# Family-style alias.
reference_runs = reference_scenarios


def labeled_rows(date="2026-12-30"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying
    the verdict, per-acceptance key quantities,
    and the portfolio quantities the receipt
    computed. Synthetic throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_tradeoff_expiry(run)
        stats = receipt.stats
        acceptances = {}
        for acceptance_id in sorted(stats["rows"]):
            row = stats["rows"][acceptance_id]
            acceptances[acceptance_id] = {
                "vendor": row["vendor"],
                "status": row["status"],
                "is_expired": row["is_expired"],
                "expired_but_still_active":
                    row["expired_but_still_active"],
                "overdue_days": row["overdue_days"],
                "triggers_fired": row["triggers_fired"],
                "unreopened_triggers":
                    row["unreopened_triggers"],
                "onboarded_before_diligence":
                    row["onboarded_before_diligence"],
                "renewal_on_expired_without_new_acceptance":
                    row["renewal_on_expired_without_new_"
                        "acceptance"],
                "verdict": row["verdict"],}
        rows.append({"module": "tradeoff_expiry_receipt",
            "scenario": run.name, "synthetic": True,
            "as_of": receipt.as_of, "verdict": receipt.verdict,
            "row_verdicts": receipt.row_verdicts,
            "row_count": stats["row_count"],
            "active_count": stats["active_count"],
            "expired_but_still_active_count":
                stats["expired_but_still_active_count"],
            "expired_but_still_active_share":
                stats["expired_but_still_active_share"],
            "total_overdue_days": stats["total_overdue_days"],
            "mean_overdue_days": stats["mean_overdue_days"],
            "max_overdue_days": stats["max_overdue_days"],
            "diligence_complete_share":
                stats["diligence_complete_share"],
            "onboarded_before_diligence_count":
                stats["onboarded_before_diligence_count"],
            "onboarded_timing_known_count":
                stats["onboarded_timing_known_count"],
            "onboarded_before_diligence_share":
                stats["onboarded_before_diligence_share"],
            "unreopened_trigger_row_count":
                stats["unreopened_trigger_row_count"],
            "unreopened_trigger_share":
                stats["unreopened_trigger_share"],
            "trigger_counts": stats["trigger_counts"],
            "unreopened_trigger_counts":
                stats["unreopened_trigger_counts"],
            "renewal_without_new_acceptance_share":
                stats["renewal_without_new_acceptance_share"],
            "acceptances": acceptances,
            "blocks": receipt.blocks, "reviews": receipt.reviews,
            "date": date,})
    return rows


__all__ = ["TradeoffRow", "SummaryRow",
    "TradeoffExpiryRun", "TradeoffExpiryReceipt",
    "audit_tradeoff_expiry", "audit_run",
    "tradeoff_breakdown", "vendor_breakdown",
    "summary", "reference_scenarios", "reference_runs",
    "labeled_rows", "RATE_DENOMINATORS",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS", "STATUSES",
    "TRIGGERS", "AI_TRIGGERS", "MAX_CLAIM_GAP",
    "EXPIRY_WARNING_DAYS",]
