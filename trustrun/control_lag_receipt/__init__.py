"""Control lag receipt.

Prior art, credited, not claimed. A BCG survey released
2026-12-08 (n=1,000) owns the control-deployment lag findings:
42% of respondents need a quarter or more to agree a control,
71% need a quarter or more to get a control live, 21% reported
manipulation of their own AI, and 32% reported data exposure.
A Cisco survey (n=8,000) owns the finding that only 21% of
respondents deploy within six months. Those figures are
self-reported survey results, and none of them enters the math
here. The CISA Known Exploited Vulnerabilities (KEV) catalog
owns the catalog itself: each entry carries a catalog entry
date and a remediation due date, most new entries now carry
3-day due dates, and the deadlines shrank in June 2026.
Governance, risk, and compliance (GRC) tools own tracking
control status over time. Two calculators price patch and fix
lag: the Rayda Patch Lag Risk Estimator estimates aggregate
breach probability from patch cadence, benchmarked against KEV
and NVD data, and the WebGuardianTech remediation deadline
calculator computes per-vulnerability exposure windows, mean
time to remediate, and BOD 26-04 deadlines, including the
3-day rule for exposed plus KEV-listed vulnerabilities. Both
calculators price patch or fix lag for vulnerabilities, not
control-deployment lag for agreed controls. None of that work,
its surveys, catalog, tools, or calculators is claimed here.
The novelty verdict is PARTIAL; only the narrowed slice below
is claimed.

The unclaimed slice built here is the open, deterministic
claim-support receipt over supplied rows only. One case
supplies per-control rows (the date a control was agreed, the
date it went live or None when it is not live yet, an optional
scope label, and an optional explicit list of in-scope KEV
ids), supplied KEV rows (CVE id, catalog entry date, due
date, optional scope label), an as-of date, and any headline
claims. The receipt never deploys a control, never patches a
vulnerability, never fetches the live KEV catalog, and never
treats a survey percentage above as a rate for any supplied
organisation. What it recomputes is the arithmetic a
control-deployment headline has to survive: how many days
each control took from agreed to live, how long each
not-yet-live control has been open at the as-of date, how many
exposed-KEV-days accumulated inside each lag window while
in-scope KEV entries sat past their due dates and the control
was not yet live, and whether the headline claims survive
those numbers.

Counting bases, stated once. All dates are ISO calendar dates
(YYYY-MM-DD); invalid date formats raise. A control row
carries control_id, agreed_date (or None when the agreed date
was not supplied), live_date (or None when the control is not
live yet), scope (a free label or None), and
in_scope_kev_ids. When in_scope_kev_ids is supplied, exactly
those KEV rows are in scope for that control; when it is
absent, every supplied KEV row counts as in scope for that
control. Scope labels on control and KEV rows are descriptive
only and never narrow scope by themselves, because silent
exclusion by label match is how exposure gets understated. A
KEV row carries kev_id (a CVE id string), catalog_entry_date,
due_date, and an optional scope label. The run carries
controls, kev_rows, as_of_date (required, because not-yet-live
accounting is meaningless without a stated as-of date), and
claims. Completed lag for a control is live_date minus
agreed_date in whole days. Still-open lag for a control that
is not live yet is as_of_date minus agreed_date, counted
separately and never blended with completed lag, because a
still-open lag is a lower bound on the final lag, not a
measurement of it. Lag intervals are half-open day counts:
the lag window is the span from agreed_date up to but not
including the end date (live_date, or as_of_date when not yet
live), so a control agreed and live on the same date has lag
0, and a control agreed on 2026-01-01 and live on 2026-01-11
has lag 10. A KEV entry is exposed-past-due over the span
from its due_date up to but not including the control end
date, and exposed-KEV-days for one control and one in-scope
KEV entry are the overlap of that span with the lag window:
max(0, end_date - max(agreed_date, due_date)) in whole days.
The boundaries follow from that formula: a control live on
the due date accrues 0 exposed days for that entry, a control
live one day after the due date accrues 1, a control agreed
after the due date accrues its full lag, and a control agreed
and live on the same date accrues 0 even when the entry was
already past due. Exposed days for a not-yet-live control run
through the as-of date and are never projected past it. A KEV
entry entered during the lag window when agreed_date is on or
before catalog_entry_date and catalog_entry_date is before the
end date. A KEV entry was past due during the lag window when
its exposed days for that control are above zero. Per-control
entered and past-due counts sum across controls as
control-KEV pairs, so one KEV entry in scope for two controls
counts twice in the pair totals; the distinct count of KEV
entries past due in any window is reported separately.
Completed-lag mean, median, minimum, maximum, and the
nearest-rank 90th percentile are computed over completed
controls only and are None when no control has completed.
Undefined quantities are None, never zero and never guessed: a
control with no agreed_date has unmeasured lag and unmeasured
exposed days, and a control naming an in-scope KEV id that
was not supplied has unmeasured exposed days, because the
missing entry could add days. Aggregate totals are None when
any control row is unmeasured for that quantity, because a
partial sum dressed as a total is how exposed days get
understated; measured subtotals are reported separately under
their own names. The same rule applies to completed-lag and
still-open-lag extremes and averages: when a live control has
no agreed_date, the completed-lag maximum and mean are None
and the measured variants are reported separately. Duplicate
control ids and duplicate KEV ids are rejected, because
per-row accounting needs unique rows. A claim naming a
control or KEV id that was not supplied blocks by name,
because the claim was presented and the receipt judges it.

Headline checks block by name, and independent reasons stack,
so one claim can carry several named blocks. An all-live claim
(controls live) blocks once per control that is not live yet,
and blocks when no controls were supplied, because there is
then nothing the claim was checked against. A per-control live
claim blocks when the named control is not live yet. A
protected claim for one control blocks when its lag window
contained exposed KEV days past due, when the control is not
live yet, and when its lag or exposed days are unmeasured; a
not-live control with exposed days carries both blocks. A
compliant claim for one control blocks when any in-scope KEV
entry was past due during its lag window, when an in-scope
entry is still past due at the as-of date while the control
is not live, and when the window is unmeasured; a case-level
compliant claim applies the same checks to every control and
blocks when no controls were supplied. A max-lag claim (a
claimed maximum agree-to-live lag in days) blocks per control
whose completed lag exceeds it, per still-open control whose
still-open lag already exceeds it, per control whose lag is
unmeasured, and per still-open control whose final lag is not
yet known even when the still-open lag is still under the
claim, because a maximum cannot be certified before the
control is live. An exposed-days cap claim blocks when total
exposed-KEV-days exceed the claimed cap, or when that total
is unmeasured. A no-exposed-days claim blocks per control
with exposed days above zero or unmeasured exposed days. A
per-KEV no-exposed-days claim blocks when that entry accrued
exposed days inside any control window, or when a control
window covering it is unmeasured. A claimed headline value
blocks when its label names no quantity this receipt
recomputes, when the named quantity is unmeasured, or when
the value differs from the recomputed one beyond tolerance.
Generic headline labels (secure, governed, best-in-class,
compliant, overall, and similar) always block, because they
name no recomputed quantity. Malformed claims raise, because
a claim that cannot be read cannot be judged. Tolerances are
auditor bars set here, not figures from any survey or
standard: day counts are integers and are compared exactly,
with no tolerance, so a max-lag or cap claim one day under
the recomputed count blocks; a claimed mean or median lag may
differ by at most half a day, and a claimed live share may
differ by at most half a percentage point.

Structural findings need no claim. A control that is not live
at the as-of date while in-scope KEV entries are past due at
the as-of date (due_date before as_of_date) blocks outright,
named per control with the past-due KEV ids, because agreed
protection is absent while known exploited entries sit past
their deadlines. A control naming an in-scope KEV id that was
not supplied blocks by name. A not-yet-live control with no
past-due in-scope entry, a control with no agreed_date, a live
control whose lag window contained exposed KEV days, an empty
case, and a case with no KEV rows supplied are reviews; with
no KEV rows supplied, exposed days are zero on the supplied
basis only, and the review states that exposure was not
checked against any catalog entry. Invalid input raises
rather than blocking: a live_date before the agreed_date, an
agreed_date after the as-of date, a live_date after the
as-of date (a future live date contradicts the as-of basis;
supply live_date as None until the control is live), a KEV
due_date before its catalog_entry_date, duplicate ids, and
malformed dates all raise ValueError.

Verdicts are BLOCK when any block fired, REVIEW when no block
fired but a review did, and READY only when neither fired.
READY means the supplied rows and claims are internally
consistent on the stated bases. It does not mean the
organisation is protected in the world; the dates and scope
lists are only as good as whoever supplied them.
"""

import datetime
import math
import re

__all__ = [
    "ControlRow", "KevRow", "SummaryRow", "ControlLagRun",
    "ControlLagReceipt", "audit_control_lag", "audit_run",
    "control_lag_breakdown", "summary", "reference_scenarios",
    "reference_runs", "labeled_rows", "QUANTITY_BASES",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS", "GENERIC_LABELS",
    "MAX_MEAN_LAG_GAP_DAYS", "MAX_SHARE_GAP",
]

# Auditor bars, set here. Not survey figures, not standard values.
# Day counts compare exactly; only averages and shares get slack.
MAX_MEAN_LAG_GAP_DAYS = 0.5
MAX_SHARE_GAP = 0.005

GENERIC_LABELS = frozenset([
    "success", "overall", "headline", "score", "result",
    "secure", "security", "governed", "governance",
    "compliant", "compliance", "best_in_class", "protected",
    "protection", "safe", "controlled", "coverage",
    "exposure", "lag", "total", "value", "impact",
    "efficiency", "live", "deployed", "ready",
])

CLAIM_LABELS = {
    "total_controls": "control rows supplied",
    "live_count": "controls live at the as-of date",
    "not_live_count": "controls not live yet at the as-of date",
    "live_share": "share of controls live at the as-of date",
    "total_kev_rows": "KEV rows supplied",
    "completed_lag_count": "controls with a measured completed lag",
    "mean_completed_lag_days":
        "mean agree-to-live lag over completed controls, days",
    "median_completed_lag_days":
        "median agree-to-live lag over completed controls, days",
    "min_completed_lag_days":
        "shortest agree-to-live lag over completed controls, days",
    "max_completed_lag_days":
        "longest agree-to-live lag over completed controls, days",
    "p90_completed_lag_days":
        "nearest-rank 90th percentile completed lag, days",
    "still_open_count": "controls still open at the as-of date",
    "max_still_open_lag_days":
        "longest still-open lag at the as-of date, days",
    "total_exposed_kev_days":
        "exposed-KEV-days inside lag windows, through live or "
        "as-of date per control",
    "total_kev_entered_during_lag_pairs":
        "control-KEV pairs where the entry entered the catalog "
        "during the lag window",
    "total_kev_past_due_during_lag_pairs":
        "control-KEV pairs where the entry was past due during "
        "the lag window",
    "distinct_kev_past_due_count":
        "distinct KEV entries past due in any lag window",
    "controls_with_exposed_days_count":
        "controls whose lag window contained exposed KEV days",
}

QUANTITY_BASES = dict(CLAIM_LABELS)

PRIOR_ART_REGISTRY = [
    {"name": "BCG control-deployment survey (2026-12-08)",
     "owns": "share needing a quarter or more to agree (42%) "
             "and to get live (71%), own-AI manipulation (21%), "
             "data exposure (32%), n=1,000",
     "used_here": "credited anchor only; no survey figure "
                  "enters the math"},
    {"name": "Cisco deployment survey",
     "owns": "only 21% deploy within six months, n=8,000",
     "used_here": "credited anchor only; no survey figure "
                  "enters the math"},
    {"name": "CISA Known Exploited Vulnerabilities catalog",
     "owns": "catalog entry dates and remediation due dates, "
             "3-day due dates for most new entries since the "
             "June 2026 deadline shrink",
     "used_here": "supplied rows only; the live catalog is "
                  "never fetched"},
    {"name": "GRC tools",
     "owns": "tracking control status over time",
     "used_here": "not used"},
    {"name": "Rayda Patch Lag Risk Estimator",
     "owns": "aggregate breach probability from patch "
             "cadence, KEV/NVD-benchmarked",
     "used_here": "not used; prices patch lag, not "
                  "control-deployment lag"},
    {"name": "WebGuardianTech remediation deadline calculator",
     "owns": "per-vulnerability exposure window, MTTR, and "
             "BOD 26-04 deadlines including the 3-day "
             "exposed-plus-KEV rule",
     "used_here": "not used; prices fix lag, not "
                  "control-deployment lag"},
]

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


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


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    return _check_bool(label, value)


def _check_optional_day_count(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(
            "%s must be an integer day count" % label)
    if value < 0:
        raise ValueError("%s must not be negative" % label)
    return value


def _parse_date(label, value):
    if isinstance(value, datetime.datetime):
        raise ValueError(
            "%s must be an ISO date string (YYYY-MM-DD)" % label)
    if isinstance(value, datetime.date):
        return value
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise ValueError(
            "%s must be an ISO date string (YYYY-MM-DD)" % label)
    try:
        return datetime.date(
            int(value[0:4]), int(value[5:7]), int(value[8:10]))
    except ValueError:
        raise ValueError(
            "%s is not a real calendar date: %s" % (label, value))


def _check_optional_date(label, value):
    if value is None:
        return None
    return _parse_date(label, value).isoformat()


def _normalise_key(value):
    return str(value).strip().lower().replace(" ", "_") \
        .replace("-", "_")


def _check_optional_label(label, value):
    if value is None:
        return None
    return _check_id(label, value)


def _check_id_list(label, value):
    if value is None:
        return None
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        raise ValueError("%s must be a list of ids" % label)
    out = [_check_id(label + " entry", item) for item in value]
    if len(set(out)) != len(out):
        raise ValueError("%s contains duplicate ids" % label)
    return out


class ControlRow(object):
    """One supplied control row. See module docstring."""

    _FIELDS = (
        "control_id", "agreed_date", "live_date", "scope",
        "in_scope_kev_ids",
    )

    def __init__(self, control_id, agreed_date=None,
                 live_date=None, scope=None,
                 in_scope_kev_ids=None):
        self.control_id = _check_id("control_id", control_id)
        self.agreed_date = _check_optional_date(
            "agreed_date", agreed_date)
        self.live_date = _check_optional_date(
            "live_date", live_date)
        if self.agreed_date is not None \
                and self.live_date is not None \
                and self.live_date < self.agreed_date:
            raise ValueError(
                "live_date before agreed_date is a contradiction")
        self.scope = _check_optional_label("scope", scope)
        self.in_scope_kev_ids = _check_id_list(
            "in_scope_kev_ids", in_scope_kev_ids)

    def to_dict(self):
        out = dict((field, getattr(self, field))
                   for field in self._FIELDS)
        if out["in_scope_kev_ids"] is not None:
            out["in_scope_kev_ids"] = list(out["in_scope_kev_ids"])
        return out


class KevRow(object):
    """One supplied KEV catalog row. See module docstring."""

    _FIELDS = (
        "kev_id", "catalog_entry_date", "due_date", "scope",
    )

    def __init__(self, kev_id, catalog_entry_date=None,
                 due_date=None, scope=None):
        self.kev_id = _check_id("kev_id", kev_id)
        if catalog_entry_date is None:
            raise ValueError("catalog_entry_date is required")
        if due_date is None:
            raise ValueError("due_date is required")
        self.catalog_entry_date = _parse_date(
            "catalog_entry_date", catalog_entry_date).isoformat()
        self.due_date = _parse_date(
            "due_date", due_date).isoformat()
        if self.due_date < self.catalog_entry_date:
            raise ValueError(
                "due_date before catalog_entry_date is a "
                "contradiction")
        self.scope = _check_optional_label("scope", scope)

    def to_dict(self):
        return dict((field, getattr(self, field))
                    for field in self._FIELDS)


_CONTROL_ALIASES = {
    "id": "control_id", "name": "control_id",
    "agreed": "agreed_date", "agreement_date": "agreed_date",
    "live": "live_date", "go_live_date": "live_date",
    "kev_ids": "in_scope_kev_ids",
    "in_scope_kevs": "in_scope_kev_ids",
}

_KEV_ALIASES = {
    "id": "kev_id", "cve_id": "kev_id", "cve": "kev_id",
    "entered": "catalog_entry_date",
    "entry_date": "catalog_entry_date",
    "catalog_date": "catalog_entry_date",
    "date_added": "catalog_entry_date",
    "due": "due_date", "remediation_due_date": "due_date",
}


def _apply_aliases(row, aliases):
    out = {}
    for key, value in row.items():
        out[aliases.get(key, key)] = value
    return out


def _as_control(row):
    if isinstance(row, ControlRow):
        return row
    if isinstance(row, dict):
        values = _apply_aliases(row, _CONTROL_ALIASES)
        unknown = set(values) - set(ControlRow._FIELDS)
        if unknown:
            raise ValueError("unknown control fields: %s"
                             % ", ".join(sorted(unknown)))
        if "control_id" not in values:
            raise ValueError("control row must name control_id")
        return ControlRow(**values)
    raise ValueError("control row must be a ControlRow or dict")


def _as_kev(row):
    if isinstance(row, KevRow):
        return row
    if isinstance(row, dict):
        values = _apply_aliases(row, _KEV_ALIASES)
        unknown = set(values) - set(KevRow._FIELDS)
        if unknown:
            raise ValueError("unknown KEV fields: %s"
                             % ", ".join(sorted(unknown)))
        if "kev_id" not in values:
            raise ValueError("KEV row must name kev_id")
        return KevRow(**values)
    raise ValueError("KEV row must be a KevRow or dict")


def _claim_list(value, label):
    if value is None:
        return []
    if isinstance(value, (str, dict)):
        return [value]
    if isinstance(value, (list, tuple)):
        return list(value)
    raise ValueError("%s must be a list of claims" % label)


def _id_claim(claim, label, id_field, aliases):
    if isinstance(claim, str):
        return _check_id(label + " " + id_field, claim)
    if isinstance(claim, dict):
        values = _apply_aliases(claim, aliases)
        if set(values) != {id_field}:
            raise ValueError("%s claim must name only %s"
                             % (label, id_field))
        return _check_id(label + " " + id_field, values[id_field])
    if isinstance(claim, (list, tuple)) and len(claim) == 1:
        return _check_id(label + " " + id_field, claim[0])
    raise ValueError("%s claim is malformed" % label)


def _check_control_claims(value, label):
    return [_id_claim(claim, label, "control_id",
                      _CONTROL_ALIASES)
            for claim in _claim_list(value, label)]


def _check_kev_claims(value, label):
    return [_id_claim(claim, label, "kev_id", _KEV_ALIASES)
            for claim in _claim_list(value, label)]


class SummaryRow(object):
    """Headline claims presented with a case."""

    def __init__(self, claimed_value=None, claimed_label=None,
                 claims_all_live=None, claims_controls_live=None,
                 claims_live=None, claims_protected=None,
                 claims_compliant=None,
                 claims_case_compliant=None,
                 claims_max_lag_days=None,
                 claims_exposed_days_cap=None,
                 claims_no_exposed_kev_days=None,
                 claims_kev_no_exposed_days=None):
        self.claimed_value = _check_optional_number(
            "claimed_value", claimed_value)
        if claimed_label is not None:
            claimed_label = _normalise_key(
                _check_id("claimed_label", claimed_label))
        self.claimed_label = claimed_label
        if (self.claimed_value is None) \
                != (self.claimed_label is None):
            raise ValueError(
                "claimed_value and claimed_label must come "
                "together")
        all_live = _check_optional_bool(
            "claims_all_live", claims_all_live)
        controls_live = _check_optional_bool(
            "claims_controls_live", claims_controls_live)
        if all_live is not None and controls_live is not None \
                and all_live != controls_live:
            raise ValueError(
                "claims_all_live and claims_controls_live "
                "disagree")
        self.claims_all_live = all_live \
            if all_live is not None else controls_live
        self.claims_live = _check_control_claims(
            claims_live, "claims_live")
        self.claims_protected = _check_control_claims(
            claims_protected, "claims_protected")
        self.claims_compliant = _check_control_claims(
            claims_compliant, "claims_compliant")
        self.claims_case_compliant = _check_optional_bool(
            "claims_case_compliant", claims_case_compliant)
        self.claims_max_lag_days = _check_optional_day_count(
            "claims_max_lag_days", claims_max_lag_days)
        self.claims_exposed_days_cap = _check_optional_day_count(
            "claims_exposed_days_cap", claims_exposed_days_cap)
        self.claims_no_exposed_kev_days = _check_optional_bool(
            "claims_no_exposed_kev_days",
            claims_no_exposed_kev_days)
        self.claims_kev_no_exposed_days = _check_kev_claims(
            claims_kev_no_exposed_days,
            "claims_kev_no_exposed_days")


def _as_summary(row):
    if row is None:
        return SummaryRow()
    if isinstance(row, SummaryRow):
        return row
    if isinstance(row, dict):
        return SummaryRow(**row)
    raise ValueError("summary must be a SummaryRow or dict")


class ControlLagRun(object):
    """One case: control rows, KEV rows, as-of date, claims."""

    def __init__(self, controls=None, kev_rows=None,
                 as_of_date=None, summary=None, name=None,
                 **claims):
        self.name = name
        if as_of_date is None:
            raise ValueError(
                "as_of_date is required for not-yet-live "
                "accounting")
        self.as_of_date = _parse_date(
            "as_of_date", as_of_date).isoformat()
        self.controls = [_as_control(row)
                         for row in (controls or [])]
        seen = set()
        for row in self.controls:
            if row.control_id in seen:
                raise ValueError("duplicate control_id: %s"
                                 % row.control_id)
            seen.add(row.control_id)
            if row.agreed_date is not None \
                    and row.agreed_date > self.as_of_date:
                raise ValueError(
                    "agreed_date after as_of_date is a "
                    "contradiction: %s" % row.control_id)
            if row.live_date is not None \
                    and row.live_date > self.as_of_date:
                raise ValueError(
                    "live_date after as_of_date is a "
                    "contradiction: %s" % row.control_id)
        self.kev_rows = [_as_kev(row) for row in (kev_rows or [])]
        seen_kev = set()
        for row in self.kev_rows:
            if row.kev_id in seen_kev:
                raise ValueError("duplicate kev_id: %s"
                                 % row.kev_id)
            seen_kev.add(row.kev_id)
        if claims:
            if summary is not None:
                raise ValueError(
                    "pass claims either in summary or as "
                    "keywords")
            summary = claims
        self.summary = _as_summary(summary)


def _run_from_dict(row):
    values = dict(row)
    name = values.pop("name", None)
    controls = values.pop("controls", None)
    kev_rows = values.pop("kev_rows", None)
    if kev_rows is None:
        kev_rows = values.pop("kev", None)
    if kev_rows is None:
        kev_rows = values.pop("kevs", None)
    as_of_date = values.pop("as_of_date", None)
    if as_of_date is None:
        as_of_date = values.pop("as_of", None)
    summary = values.pop("summary", None)
    if values and summary is not None:
        raise ValueError("pass claims either in summary or as keys")
    if values:
        summary = values
    return ControlLagRun(controls=controls, kev_rows=kev_rows,
                         as_of_date=as_of_date, summary=summary,
                         name=name)


def _as_run(run, name=None):
    if isinstance(run, ControlLagRun):
        if name is not None:
            run.name = name
        return run
    if isinstance(run, dict):
        result = _run_from_dict(run)
        if name is not None:
            result.name = name
        return result
    raise ValueError("run must be a ControlLagRun or dict")


def _days(start_iso, end_iso):
    start = _parse_date("date", start_iso)
    end = _parse_date("date", end_iso)
    return (end - start).days


def _control_stats(run, row, kev_by_id):
    is_live = row.live_date is not None
    end_date = row.live_date if is_live else run.as_of_date
    if row.in_scope_kev_ids is None:
        scope_basis = "all_supplied_kev_rows"
        resolved_ids = [kev.kev_id for kev in run.kev_rows]
        unknown_ids = []
    else:
        scope_basis = "explicit_list"
        resolved_ids = [kev_id for kev_id in row.in_scope_kev_ids
                        if kev_id in kev_by_id]
        unknown_ids = [kev_id for kev_id in row.in_scope_kev_ids
                       if kev_id not in kev_by_id]
    lag_days = None
    still_open_lag_days = None
    if row.agreed_date is not None:
        if is_live:
            lag_days = _days(row.agreed_date, row.live_date)
        else:
            still_open_lag_days = _days(
                row.agreed_date, run.as_of_date)
    exposed_by_kev = {}
    entered_ids = []
    past_due_ids = []
    past_due_at_as_of_ids = []
    for kev_id in resolved_ids:
        kev = kev_by_id[kev_id]
        if not is_live and kev.due_date < run.as_of_date:
            past_due_at_as_of_ids.append(kev_id)
        if row.agreed_date is None:
            continue
        overlap_start = max(row.agreed_date, kev.due_date)
        exposed = max(0, _days(overlap_start, end_date))
        exposed_by_kev[kev_id] = exposed
        if exposed > 0:
            past_due_ids.append(kev_id)
        if row.agreed_date <= kev.catalog_entry_date < end_date:
            entered_ids.append(kev_id)
    if row.agreed_date is None or unknown_ids:
        exposed_kev_days = None
        entered_count = None
        past_due_count = None
    else:
        exposed_kev_days = sum(exposed_by_kev.values())
        entered_count = len(entered_ids)
        past_due_count = len(past_due_ids)
    return {
        "control_id": row.control_id,
        "scope": row.scope,
        "agreed_date": row.agreed_date,
        "live_date": row.live_date,
        "is_live": is_live,
        "end_date": end_date,
        "scope_basis": scope_basis,
        "in_scope_kev_ids": resolved_ids,
        "unknown_in_scope_kev_ids": unknown_ids,
        "in_scope_kev_count": len(resolved_ids),
        "lag_days": lag_days,
        "still_open_lag_days": still_open_lag_days,
        "exposed_kev_days": exposed_kev_days,
        "exposed_kev_days_measured": sum(
            exposed_by_kev.values()) if exposed_by_kev else (
                0 if row.agreed_date is not None else None),
        "exposed_days_by_kev": exposed_by_kev,
        "kev_entered_during_lag_count": entered_count,
        "kev_entered_during_lag_ids": entered_ids,
        "kev_past_due_during_lag_count": past_due_count,
        "kev_past_due_during_lag_ids": past_due_ids,
        "kev_past_due_at_as_of_ids": past_due_at_as_of_ids,
    }


def _total(stats, key):
    values = [row[key] for row in stats]
    if not values or any(value is None for value in values):
        return None
    return sum(values)


def _measured_subtotal(stats, key):
    values = [row[key] for row in stats if row[key] is not None]
    return sum(values) if values else None


def _median(values):
    ordered = sorted(values)
    count = len(ordered)
    middle = count // 2
    if count % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def _p90(values):
    ordered = sorted(values)
    rank = int(math.ceil(0.9 * len(ordered)))
    return ordered[max(0, rank - 1)]


def _lag_aggregate(controls, key, subset):
    """Aggregate over a subset; None if any subset row unmeasured."""
    rows = [row for row in controls if subset(row)]
    measured = [row[key] for row in rows if row[key] is not None]
    complete = bool(rows) and len(measured) == len(rows)
    return rows, measured, complete


def _case_stats(run):
    kev_by_id = dict((row.kev_id, row) for row in run.kev_rows)
    controls = [_control_stats(run, row, kev_by_id)
                for row in run.controls]
    live = [row for row in controls if row["is_live"]]
    not_live = [row for row in controls if not row["is_live"]]
    stats = {
        "as_of_date": run.as_of_date,
        "controls": controls,
        "kev_rows": [row.to_dict() for row in run.kev_rows],
        "total_controls": len(controls),
        "live_count": len(live),
        "not_live_count": len(not_live),
        "live_share": (len(live) / float(len(controls)))
            if controls else None,
        "total_kev_rows": len(run.kev_rows),
        "still_open_count": len(not_live),
    }
    completed_rows, completed, completed_complete = \
        _lag_aggregate(controls, "lag_days",
                       lambda row: row["is_live"])
    stats["completed_lag_count"] = len(completed)
    stats["completed_lag_measured_count"] = len(completed)
    for suffix, func in (
            ("mean", lambda vals: sum(vals) / float(len(vals))),
            ("median", _median),
            ("min", min), ("max", max), ("p90", _p90)):
        key = "%s_completed_lag_days" % suffix
        stats[key] = func(completed) \
            if completed and completed_complete else None
        stats[key + "_measured"] = func(completed) \
            if completed else None
    open_rows, still_open, open_complete = _lag_aggregate(
        controls, "still_open_lag_days",
        lambda row: not row["is_live"])
    stats["still_open_lag_measured_count"] = len(still_open)
    for suffix, func in (
            ("mean", lambda vals: sum(vals) / float(len(vals))),
            ("median", _median), ("max", max)):
        key = "%s_still_open_lag_days" % suffix
        stats[key] = func(still_open) \
            if still_open and open_complete else None
        stats[key + "_measured"] = func(still_open) \
            if still_open else None
    totals = {
        "total_exposed_kev_days": "exposed_kev_days",
        "total_kev_entered_during_lag_pairs":
            "kev_entered_during_lag_count",
        "total_kev_past_due_during_lag_pairs":
            "kev_past_due_during_lag_count",
    }
    for total_key, row_key in totals.items():
        stats[total_key] = _total(controls, row_key)
        stats[total_key + "_measured"] = _measured_subtotal(
            controls, row_key)
    exposed_completed = [row for row in controls
                         if row["is_live"]]
    exposed_open = [row for row in controls
                    if not row["is_live"]]
    stats["total_exposed_kev_days_completed_controls"] = \
        _total(exposed_completed, "exposed_kev_days")
    stats["total_exposed_kev_days_still_open_controls"] = \
        _total(exposed_open, "exposed_kev_days")
    distinct_past_due = set()
    for row in controls:
        distinct_past_due.update(
            row["kev_past_due_during_lag_ids"])
    stats["distinct_kev_past_due_count_measured"] = \
        len(distinct_past_due)
    if not controls or any(
            row["exposed_kev_days"] is None for row in controls):
        stats["distinct_kev_past_due_count"] = None
        stats["controls_with_exposed_days_count"] = None
    else:
        stats["distinct_kev_past_due_count"] = \
            len(distinct_past_due)
        stats["controls_with_exposed_days_count"] = sum(
            1 for row in controls if row["exposed_kev_days"] > 0)
    stats["controls_with_exposed_days_count_measured"] = sum(
        1 for row in controls
        if row["exposed_kev_days"] is not None
        and row["exposed_kev_days"] > 0)
    return stats


def _fmt(value):
    if value is None:
        return "unmeasured"
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return "%.4g" % value


def _structural_findings(run, stats, blocks, reviews):
    if not stats["controls"]:
        reviews.append("empty_case: no control rows supplied")
    if not run.kev_rows:
        reviews.append(
            "no_kev_rows_supplied: exposed days are zero on "
            "the supplied basis only; exposure was not checked "
            "against any catalog entry")
    for entry in stats["controls"]:
        name = entry["control_id"]
        for kev_id in entry["unknown_in_scope_kev_ids"]:
            blocks.append(
                "in_scope_kev_unknown:%s names in-scope KEV %s, "
                "which was not supplied" % (name, kev_id))
        if entry["agreed_date"] is None:
            reviews.append(
                "agreed_date_unstated:%s lag and exposed days "
                "are unmeasured" % name)
        if not entry["is_live"]:
            if entry["kev_past_due_at_as_of_ids"]:
                blocks.append(
                    "not_live_with_past_due_kev:%s not live at "
                    "%s while in-scope KEV entries are past "
                    "due: %s"
                    % (name, run.as_of_date,
                       ", ".join(
                           entry["kev_past_due_at_as_of_ids"])))
            else:
                reviews.append(
                    "control_not_live:%s still open at %s, "
                    "still-open lag %s days"
                    % (name, run.as_of_date,
                       _fmt(entry["still_open_lag_days"])))
        elif entry["exposed_kev_days"]:
            reviews.append(
                "exposed_kev_days_during_lag:%s lag window "
                "contained %s exposed-KEV-days past due"
                % (name, _fmt(entry["exposed_kev_days"])))


def _lookup(stats):
    return dict((row["control_id"], row)
                for row in stats["controls"])


def _all_live_findings(run, stats, blocks):
    if run.summary.claims_all_live:
        if not stats["controls"]:
            blocks.append(
                "all_live_no_controls: claim presented with no "
                "control rows to check")
        for entry in stats["controls"]:
            if not entry["is_live"]:
                blocks.append(
                    "all_live_not_live:%s not live at %s"
                    % (entry["control_id"], run.as_of_date))
    entries = _lookup(stats)
    for control_id in run.summary.claims_live:
        entry = entries.get(control_id)
        if entry is None:
            blocks.append(
                "live_unknown_control:%s was not supplied"
                % control_id)
        elif not entry["is_live"]:
            blocks.append(
                "live_not_live:%s not live at %s"
                % (control_id, run.as_of_date))


def _protected_findings(run, stats, blocks):
    entries = _lookup(stats)
    for control_id in run.summary.claims_protected:
        entry = entries.get(control_id)
        if entry is None:
            blocks.append(
                "protected_unknown_control:%s was not supplied"
                % control_id)
            continue
        if not entry["is_live"]:
            blocks.append(
                "protected_not_live:%s not live at %s"
                % (control_id, run.as_of_date))
        if entry["exposed_kev_days"] is None:
            blocks.append(
                "protected_unmeasured:%s lag window exposure "
                "is unmeasured" % control_id)
        elif entry["exposed_kev_days"] > 0:
            blocks.append(
                "protected_exposed_during_lag:%s lag window "
                "contained %s exposed-KEV-days past due"
                % (control_id, _fmt(entry["exposed_kev_days"])))


def _compliant_blocks(prefix, entry, run):
    name = entry["control_id"]
    out = []
    if entry["exposed_kev_days"] is None:
        out.append(
            "%s_unmeasured:%s lag window exposure is "
            "unmeasured" % (prefix, name))
    elif entry["exposed_kev_days"] > 0:
        out.append(
            "%s_past_due_during_lag:%s in-scope KEV entries "
            "were past due during the lag window: %s"
            % (prefix, name,
               ", ".join(entry["kev_past_due_during_lag_ids"])))
    if not entry["is_live"] \
            and entry["kev_past_due_at_as_of_ids"]:
        out.append(
            "%s_still_past_due_at_as_of:%s not live at %s "
            "while in-scope KEV entries are past due: %s"
            % (prefix, name, run.as_of_date,
               ", ".join(entry["kev_past_due_at_as_of_ids"])))
    return out


def _compliant_findings(run, stats, blocks):
    entries = _lookup(stats)
    for control_id in run.summary.claims_compliant:
        entry = entries.get(control_id)
        if entry is None:
            blocks.append(
                "compliant_unknown_control:%s was not supplied"
                % control_id)
            continue
        blocks.extend(_compliant_blocks("compliant", entry, run))
    if run.summary.claims_case_compliant:
        if not stats["controls"]:
            blocks.append(
                "case_compliant_no_controls: claim presented "
                "with no control rows to check")
        for entry in stats["controls"]:
            blocks.extend(_compliant_blocks(
                "case_compliant", entry, run))


def _max_lag_findings(run, stats, blocks):
    claimed = run.summary.claims_max_lag_days
    if claimed is None:
        return
    if not stats["controls"]:
        blocks.append(
            "max_lag_no_controls: claim presented with no "
            "control rows to check")
        return
    for entry in stats["controls"]:
        name = entry["control_id"]
        if entry["agreed_date"] is None:
            blocks.append(
                "max_lag_unmeasured:%s agreed date not "
                "supplied, lag unmeasured" % name)
        elif entry["is_live"]:
            if entry["lag_days"] > claimed:
                blocks.append(
                    "max_lag_exceeded:%s agree-to-live lag %s "
                    "days exceeds claimed maximum %s"
                    % (name, _fmt(entry["lag_days"]),
                       _fmt(claimed)))
        elif entry["still_open_lag_days"] > claimed:
            blocks.append(
                "max_lag_exceeded:%s still-open lag %s days "
                "already exceeds claimed maximum %s"
                % (name, _fmt(entry["still_open_lag_days"]),
                   _fmt(claimed)))
        else:
            blocks.append(
                "max_lag_unmeasured:%s not live yet, final "
                "agree-to-live lag is not yet known" % name)


def _exposed_cap_findings(run, stats, blocks):
    cap = run.summary.claims_exposed_days_cap
    if cap is not None:
        total = stats["total_exposed_kev_days"]
        if total is None:
            blocks.append(
                "exposed_days_cap_unmeasured: total "
                "exposed-KEV-days are unmeasured on the "
                "supplied rows")
        elif total > cap:
            blocks.append(
                "exposed_days_cap_exceeded: claimed cap %s "
                "days, recomputed total exposed-KEV-days %s"
                % (_fmt(cap), _fmt(total)))
    if run.summary.claims_no_exposed_kev_days:
        if not stats["controls"]:
            blocks.append(
                "no_exposed_kev_days_no_controls: claim "
                "presented with no control rows to check")
        for entry in stats["controls"]:
            name = entry["control_id"]
            if entry["exposed_kev_days"] is None:
                blocks.append(
                    "no_exposed_kev_days_unmeasured:%s exposed "
                    "days are unmeasured" % name)
            elif entry["exposed_kev_days"] > 0:
                blocks.append(
                    "no_exposed_kev_days_contradicted:%s lag "
                    "window contained %s exposed-KEV-days"
                    % (name, _fmt(entry["exposed_kev_days"])))


def _kev_claim_findings(run, stats, blocks):
    kev_ids = set(row.kev_id for row in run.kev_rows)
    for kev_id in run.summary.claims_kev_no_exposed_days:
        if kev_id not in kev_ids:
            blocks.append(
                "kev_no_exposed_unknown_kev:%s was not supplied"
                % kev_id)
            continue
        total = 0
        unmeasured = False
        for entry in stats["controls"]:
            if kev_id not in entry["in_scope_kev_ids"]:
                continue
            if entry["exposed_kev_days"] is None:
                unmeasured = True
            total += entry["exposed_days_by_kev"].get(kev_id, 0)
        if total > 0:
            blocks.append(
                "kev_no_exposed_contradicted:%s accrued %s "
                "exposed days inside control lag windows"
                % (kev_id, _fmt(total)))
        if unmeasured:
            blocks.append(
                "kev_no_exposed_unmeasured:%s a control window "
                "covering this entry is unmeasured" % kev_id)


def _matches(label, claimed, value):
    if value is None:
        return False
    if label == "live_share":
        return abs(claimed - value) <= MAX_SHARE_GAP
    if label in ("mean_completed_lag_days",
                 "median_completed_lag_days",
                 "mean_still_open_lag_days",
                 "median_still_open_lag_days"):
        return abs(claimed - value) <= MAX_MEAN_LAG_GAP_DAYS
    return claimed == value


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
            "headline_unknown_quantity:%s is not recomputed "
            "here" % label)
        return
    value = stats.get(label)
    if value is None:
        blocks.append(
            "headline_unmeasured:%s is unmeasured on the "
            "supplied rows" % label)
    elif not _matches(label, claimed, value):
        blocks.append(
            "headline_mismatch:%s claimed %s, recomputed %s"
            % (label, _fmt(claimed), _fmt(value)))


class ControlLagReceipt(object):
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


def audit_control_lag(run, name=None):
    run = _as_run(run, name=name)
    stats = _case_stats(run)
    blocks = []
    reviews = []
    _structural_findings(run, stats, blocks, reviews)
    _all_live_findings(run, stats, blocks)
    _protected_findings(run, stats, blocks)
    _compliant_findings(run, stats, blocks)
    _max_lag_findings(run, stats, blocks)
    _exposed_cap_findings(run, stats, blocks)
    _kev_claim_findings(run, stats, blocks)
    _value_claim_findings(run, stats, blocks)
    return ControlLagReceipt(run, stats, blocks, reviews)


audit_run = audit_control_lag


def control_lag_breakdown(run):
    return audit_control_lag(run).stats


def summary(receipt):
    stats = receipt.stats
    return {
        "verdict": receipt.verdict,
        "total_controls": stats["total_controls"],
        "live_count": stats["live_count"],
        "not_live_count": stats["not_live_count"],
        "median_completed_lag_days":
            stats["median_completed_lag_days"],
        "total_exposed_kev_days": stats["total_exposed_kev_days"],
        "blocks": list(receipt.blocks),
        "reviews": list(receipt.reviews),
    }


def _control(**overrides):
    values = {"control_id": "mfa", "agreed_date": "2026-01-01",
              "live_date": "2026-01-11", "scope": "identity",
              "in_scope_kev_ids": None}
    values.update(overrides)
    return ControlRow(**values)


def _kev(**overrides):
    values = {"kev_id": "CVE-2026-0001",
              "catalog_entry_date": "2025-12-20",
              "due_date": "2026-01-21", "scope": "identity"}
    values.update(overrides)
    return KevRow(**values)


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, claims=None, controls=None, kev_rows=None,
              as_of_date="2026-02-01"):
    return ControlLagRun(
        controls=[_control()] if controls is None else controls,
        kev_rows=[_kev()] if kev_rows is None else kev_rows,
        as_of_date=as_of_date,
        summary=claims if claims is not None else SummaryRow(),
        name=name)


def reference_scenarios():
    """Synthetic scenarios with round dates.

    Default control: agreed 2026-01-01, live 2026-01-11, lag
    10 days. Default KEV entry: entered 2025-12-20, due
    2026-01-21, after the live date, so exposed days are 0.
    As-of date 2026-02-01 throughout.
    """
    exposed_kev = _kev(catalog_entry_date="2026-01-05",
                       due_date="2026-01-11")
    slow = _control(live_date="2026-01-31")
    return [
        _scenario("clean_live_ready",
            claims=_claims(claims_all_live=True,
                claims_live=["mfa"], claims_protected=["mfa"],
                claims_compliant=["mfa"],
                claims_case_compliant=True,
                claims_max_lag_days=10,
                claims_exposed_days_cap=0,
                claims_no_exposed_kev_days=True,
                claims_kev_no_exposed_days=["CVE-2026-0001"],
                claimed_value=0,
                claimed_label="total_exposed_kev_days")),
        _scenario("not_live_past_due_block",
            controls=[_control(live_date=None)],
            kev_rows=[_kev(due_date="2026-01-10")],
            claims=_claims(claims_all_live=True,
                claims_protected=["mfa"],
                claims_compliant=["mfa"])),
        _scenario("exposed_during_lag_protected_block",
            controls=[slow], kev_rows=[exposed_kev],
            claims=_claims(claims_protected=["mfa"],
                claims_compliant=["mfa"],
                claims_max_lag_days=30,
                claims_exposed_days_cap=10)),
        _scenario("live_on_due_date_ready",
            kev_rows=[_kev(catalog_entry_date="2026-01-01",
                           due_date="2026-01-11")],
            claims=_claims(claims_protected=["mfa"],
                claims_case_compliant=True,
                claims_exposed_days_cap=0)),
        _scenario("agreed_after_due_full_lag_exposed_block",
            controls=[_control(agreed_date="2026-01-21",
                               live_date="2026-01-31")],
            kev_rows=[_kev(due_date="2026-01-11")],
            claims=_claims(claims_protected=["mfa"],
                claims_exposed_days_cap=5)),
        _scenario("max_lag_exceeded_block",
            claims=_claims(claims_max_lag_days=7)),
        _scenario("exposed_cap_exceeded_block",
            controls=[slow], kev_rows=[exposed_kev],
            claims=_claims(claims_exposed_days_cap=19)),
        _scenario("generic_headline_block",
            claims=_claims(claimed_value=1,
                claimed_label="secure")),
        _scenario("unknown_control_block",
            claims=_claims(claims_protected=["ghost"])),
        _scenario("unknown_kev_block",
            claims=_claims(
                claims_kev_no_exposed_days=["CVE-9999-9999"])),
        _scenario("unmeasured_agreed_block",
            controls=[_control(agreed_date=None)],
            claims=_claims(claims_protected=["mfa"],
                claims_max_lag_days=30,
                claims_exposed_days_cap=0)),
        _scenario("not_live_no_past_due_review",
            controls=[_control(live_date=None)],
            kev_rows=[_kev(catalog_entry_date="2026-01-15",
                           due_date="2026-03-01")]),
        _scenario("empty_case_review", controls=[]),
        _scenario("two_controls_median_ready",
            controls=[_control(),
                      _control(control_id="edr",
                               live_date="2026-01-21",
                               scope="endpoint")],
            claims=_claims(claims_all_live=True,
                claims_max_lag_days=20,
                claimed_value=15,
                claimed_label="median_completed_lag_days")),
        _scenario("still_open_max_lag_unmeasured_block",
            controls=[_control(agreed_date="2026-01-25",
                               live_date=None)],
            kev_rows=[_kev(catalog_entry_date="2026-01-15",
                           due_date="2026-03-01")],
            claims=_claims(claims_max_lag_days=30)),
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
        receipt = audit_control_lag(run)
        stats = receipt.stats
        first = stats["controls"][0] if stats["controls"] else {}
        rows.append({"module": "control_lag_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_controls": stats["total_controls"],
            "live_count": stats["live_count"],
            "not_live_count": stats["not_live_count"],
            "median_completed_lag_days":
                stats["median_completed_lag_days"],
            "max_completed_lag_days":
                stats["max_completed_lag_days"],
            "max_still_open_lag_days":
                stats["max_still_open_lag_days"],
            "total_exposed_kev_days":
                stats["total_exposed_kev_days"],
            "lag_days": first.get("lag_days"),
            "still_open_lag_days":
                first.get("still_open_lag_days"),
            "exposed_kev_days": first.get("exposed_kev_days"),
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date})
    return rows
