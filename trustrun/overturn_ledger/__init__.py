"""Overturn ledger receipt.

Prior art, credited, not claimed. KFF's
analysis of CMS Medicare Advantage data
for 2024 (kff.org, verified 2026-12-29)
reports 52.8 million prior-authorization
determinations, 4.1 million (7.7 percent)
fully or partially denied, 11.5 percent
of denials appealed, and 80.7 percent of
appeals partially or fully overturned.
Those figures are KFF's and CMS's, not
claimed; they set the magnitudes the
synthetic reference rows mirror. The CMS
interoperability and prior-authorization
final rule CMS-0057-F (cms.gov, verified
2026-12-29) requires impacted payers to
post aggregated prior-authorization
metrics annually from 2026: approved,
denied, and approved-after-appeal
percentages, the share where the review
timeframe was extended and the request
approved, and average and median decision
times, for standard and expedited
requests separately, with decision
timeframes of 7 calendar days for
standard requests and 72 hours for
expedited requests. Aggregation and
ranking of those postings already exist
and are not claimed: AuthDenied
(authdenied.com/data) already collects
1,301 of 1,429 reporting plans for
CY2025 into a paid dataset, and the
Coverage Rights MCP already serves 15
insurers' CMS-0057-F metrics plus
California independent-medical-review
outcomes with cohort ranking. Novelty
here is partial, and stated as such.

The unclaimed slice built here is an
independent auditor receipt over supplied
posting rows. It does not scrape
anything, does not aggregate or rank
payers as a dataset product, and does not
republish a posting. Rows are supplied
by the operator. The receipt recomputes
every rate on its explicit denominator,
names that denominator, and refuses to
let one denominator wear another's label.
The headline trap is the overturn rate:
overturned divided by appealed is the
share of appeals that succeeded, while
overturned divided by denied and
overturned divided by requests are far
smaller numbers answering different
questions. A headline labelled overturn
rate that carries either of those values
blocks by name as denominator
conflation. The same check catches a
denial rate that is really the final
denial rate after appeal, and an
approval rate that quietly includes
approvals won on appeal. Because only a
selected subset of denials is appealed
(KFF: 11.5 percent in 2024), overturns
are never extrapolated to unappealed
denials: an estimated wrongful denials
quantity is refused by name and stays
None, because the appealed subset cannot
sign a claim about denials nobody
appealed.

Definitions, stated plainly. Each row is
one payer, contract, or plan posting for
one program, one period, and one request
type (standard, expedited, or combined).
Counts are supplied where the posting
carries them and are None where it does
not; a percentage-only row carries posted
rates (fractions between 0 and 1) with no
counts and is labelled as such. Denied
is denied_full plus denied_partial where
both are supplied, or denied_total where
that is supplied instead; overturned is
built the same way from its parts or its
total. Rates are recomputed only from
counts: denial_rate is denied/requests,
appeal_rate is appealed/denied,
overturn_rate_appealed is
overturned/appealed,
overturn_share_of_denials is
overturned/denied,
overturn_share_of_requests is
overturned/requests,
unappealed_denial_share is
(denied-appealed)/denied,
final_denial_rate_after_appeal is
(denied-overturned)/requests,
approval_rate is approved/requests
(initial approvals, before appeal),
approval_rate_after_appeal is
(approved+overturned)/requests, and
extension_share is
extended_approved/requests. Undefined
quantities are None, never zero and
never guessed from a posted percentage:
a rate whose denominator count is
missing does not exist in this receipt.
Pooled rates over the supplied set are
count-weighted sums over canonical rows,
never an average of percentages; a
rollup row is excluded from the pool
when its contract rows are supplied, and
a combined row is excluded when its
standard and expedited split is supplied,
so nothing is counted twice. Rows from
different programs, periods, request
types, partial-denial bases, or
drugs-included bases are not directly
comparable, and ranking across those
bases is refused by name.

Scope: a deterministic audit over
supplied rows. It fetches nothing and
judges the arithmetic and the claims,
not whether a payer's denial rate is
acceptable; a high but accurately posted
denial rate is not a block, while a low
headline built on the wrong denominator
is. Thresholds are auditor bars set
here, not findings from the credited
work. The reference runs are
deterministic synthetic rows for invented
payers, labelled synthetic, with
magnitudes mirroring the KFF 2024 rates
above so the receipt logic can be
tested. They are not measurements of any
payer.
"""

import math

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited work. Rates are fractions
# between 0 and 1.
# A claimed rate may differ from the measured
# one by rounding, not substance: half a
# percentage point.
MAX_CLAIM_GAP = 0.005
# A posted percentage may differ from the
# count-recomputed rate by rounding to the
# nearest whole percent, plus a hair.
MAX_POSTED_GAP = 0.006
# Approved plus denied may exceed requests by
# this share before the counts are impossible
# rather than rounded.
MAX_OVERCOUNT_SHARE = 0.005
# A rollup rate may differ from the
# count-weighted contract rate by this much.
MAX_ROLLUP_GAP = 0.005
# Appealed counts below this leave the
# overturn rate unstable: at n=30 a rate near
# one half carries a Wilson half-width near
# eighteen points.
MIN_APPEALED_FOR_STABLE_RATE = 30
MIN_DENIED_FOR_STABLE_RATE = 30
# "Low denial" with no threshold supplied is
# signed only at or below this denial rate.
DEFAULT_LOW_DENIAL_THRESHOLD = 0.10
# "Appeals rarely succeed" is signed only at
# or below this overturn rate on appealed.
MAX_RARELY_SUCCEED_RATE = 0.25
# CMS-0057-F decision timeframes, in days.
STANDARD_TIMEFRAME_DAYS = 7.0
EXPEDITED_TIMEFRAME_DAYS = 3.0
# A median decision time past this is not a
# timeframe breach, it is a posting that
# needs a human to look at it.
MAX_SANE_MEDIAN_DAYS = 30.0
# Average and median decision times further
# apart than this ratio are wildly
# inconsistent for one request stream.
MAX_AVG_MEDIAN_RATIO = 10.0
# Combined-row masking: the expedited denial
# rate clears the combined rate by this much
# and at least doubles it.
MASKING_GAP = 0.10
MASKING_RATIO = 2.0
# Wilson interval z for a 95 percent band.
WILSON_Z = 1.96

REQUEST_TYPES = ("standard", "expedited",
                 "combined")
PARTIAL_DENIAL_BASES = ("denial", "approval")

COUNT_FIELDS = (
    "requests", "approved", "denied_full",
    "denied_partial", "denied_total",
    "appealed", "overturned_full",
    "overturned_partial", "overturned_total",
    "extended_approved",
)
POSTED_FIELDS = (
    "posted_approved_rate",
    "posted_denied_rate",
    "posted_approved_after_appeal_rate",
    "posted_extension_rate",
)

# Every recomputed rate and the denominator
# it is computed on, named so a reader can
# re-derive each number from the counts.
RATE_DENOMINATORS = {
    "denial_rate": "denied/requests",
    "approval_rate": "approved/requests",
    "approval_rate_after_appeal": (
        "(approved+overturned)/requests"),
    "appeal_rate": "appealed/denied",
    "overturn_rate_appealed": (
        "overturned/appealed"),
    "overturn_share_of_denials": (
        "overturned/denied"),
    "overturn_share_of_requests": (
        "overturned/requests"),
    "unappealed_denial_share": (
        "(denied-appealed)/denied"),
    "final_denial_rate_after_appeal": (
        "(denied-overturned)/requests"),
    "extension_share": (
        "extended_approved/requests"),
    "denials_per_1000_members": (
        "denied/members*1000"),
}

CLAIM_KEYS = (
    "denial_rate",
    "approval_rate",
    "appeal_rate",
    "overturn_rate",
    "overturn_rate_appealed",
    "overturn_share_of_denials",
    "overturn_share_of_requests",
    "unappealed_denial_share",
    "final_denial_rate",
    "final_denial_rate_after_appeal",
    "extension_share",
    "denials_per_1000_members",
    "estimated_wrongful_denials",
    "wrongful_denial_rate",
    "low_denial",
    "low_denial_threshold",
    "most_denials_overturned",
    "appeals_rarely_succeed",
    "fast_decisions",
    "headline",
    "headline_label",
)
# Claimed keys that are aliases for a measured
# quantity under its explicit name. An
# unqualified overturn_rate promises
# overturned/appealed; anything else wearing
# that label is the conflation this receipt
# exists to catch.
CLAIM_ALIASES = {
    "overturn_rate": "overturn_rate_appealed",
    "final_denial_rate": (
        "final_denial_rate_after_appeal"),
}
HEADLINE_LABELS = {
    "overturn_rate": "overturn_rate_appealed",
    "appeals_overturned": (
        "overturn_rate_appealed"),
    "denial_rate": "denial_rate",
    "approval_rate": "approval_rate",
    "appeal_rate": "appeal_rate",
    "final_denial_rate": (
        "final_denial_rate_after_appeal"),
    "extension_share": "extension_share",
    "extension_rate": "extension_share",
}
# Quantities a conflated headline or claim may
# secretly be carrying, per promised quantity.
CONFLATION_ALTERNATES = {
    "overturn_rate_appealed": (
        "overturn_share_of_denials",
        "overturn_share_of_requests"),
    "denial_rate": (
        "final_denial_rate_after_appeal",),
    "approval_rate": (
        "approval_rate_after_appeal",),
}
REFUSED_CLAIMS = (
    "estimated_wrongful_denials",
    "wrongful_denial_rate",
)

PRIOR_ART_REGISTRY = (
    {
        "name": "KFF Medicare Advantage "
                "prior-authorization analysis",
        "source": (
            "KFF analysis of CMS Medicare "
            "Advantage data, verified on "
            "kff.org 2026-12-29"),
        "date": "2024 data",
        "owns": (
            "the published magnitudes: 52.8M "
            "determinations, 4.1M (7.7%) fully "
            "or partially denied, 11.5% of "
            "denials appealed, 80.7% of "
            "appeals partially or fully "
            "overturned"),
        "not_claimed": (
            "every number in that analysis; "
            "the synthetic reference rows "
            "mirror its rates for invented "
            "payers and measure no real payer"),
    },
    {
        "name": "CMS-0057-F prior-authorization "
                "metrics posting",
        "source": (
            "CMS interoperability and prior-"
            "authorization final rule, "
            "verified on cms.gov 2026-12-29"),
        "date": "2026",
        "owns": (
            "the requirement that impacted "
            "payers post aggregated metrics "
            "annually from 2026 (approved, "
            "denied, and approved-after-appeal "
            "percentages, extension share, "
            "average and median decision "
            "times, standard and expedited "
            "separately) and the 7-day "
            "standard and 72-hour expedited "
            "decision timeframes"),
        "not_claimed": (
            "the rule, the metric list, and "
            "the timeframes; this receipt "
            "audits supplied postings against "
            "that list, it does not set it"),
    },
    {
        "name": "AuthDenied dataset",
        "source": (
            "authdenied.com/data, verified "
            "2026-12-29"),
        "date": "CY2025 data",
        "owns": (
            "collecting 1,301 of 1,429 "
            "reporting plans' postings into a "
            "paid dataset"),
        "not_claimed": (
            "collection and aggregation of "
            "postings already exist there; "
            "this receipt scrapes nothing and "
            "sells no dataset"),
    },
    {
        "name": "Coverage Rights MCP",
        "source": (
            "verified 2026-12-29"),
        "date": "2026",
        "owns": (
            "serving 15 insurers' CMS-0057-F "
            "metrics plus California "
            "independent-medical-review "
            "outcomes with cohort ranking"),
        "not_claimed": (
            "serving metrics and ranking "
            "cohorts already exist there; the "
            "slice here is the auditor receipt "
            "that recomputes each rate on its "
            "named denominator and checks a "
            "claim against the whole supplied "
            "posting set"),
    },
)


def _check_id(label, value):
    if not isinstance(value, str) or not value:
        raise ValueError(
            "%s must be a non-empty string" % label)
    return value


def _check_optional_id(label, value):
    if value is None:
        return None
    return _check_id(label, value)


def _check_number(label, value):
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number" % label)
    if value != value or value in (
            float("inf"), float("-inf")):
        raise ValueError(
            "%s must be finite" % label)
    return float(value)


def _check_rate(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0.0 or value > 1.0:
        raise ValueError(
            "%s must be between 0 and 1" % label)
    return value


def _check_count(label, value):
    # Negative counts are a validation error,
    # not a receipt block: a posting cannot
    # carry minus three appeals, so the row
    # itself is malformed before any audit.
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(
            value, int):
        raise ValueError(
            "%s must be an integer or None" % label)
    if value < 0:
        raise ValueError(
            "%s must be at least 0" % label)
    return value


def _check_days(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0.0:
        raise ValueError(
            "%s must be at least 0" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValueError(
            "%s must be a bool or None" % label)
    return value


class PostingRow(object):
    """One supplied posting row.

    Counts are None where the posting does
    not carry them. A row with posted rates
    and no counts is percentage-only and is
    labelled as such in the receipt; its
    count-based rates stay None, because a
    percentage without its denominator cannot
    be recomputed or pooled. partial_denial_
    basis says whether partial denials were
    counted as denials or as approvals, and
    drugs_excluded whether drug requests are
    outside the posting; either being None
    leaves comparability unproven, reported,
    never assumed.
    """

    def __init__(self, payer_id, program, period,
                 request_type="combined",
                 contract_id=None,
                 requests=None, approved=None,
                 denied_full=None,
                 denied_partial=None,
                 denied_total=None,
                 appealed=None,
                 overturned_full=None,
                 overturned_partial=None,
                 overturned_total=None,
                 extended_approved=None,
                 decision_time_avg_days=None,
                 decision_time_median_days=None,
                 members=None, source_url=None,
                 partial_denial_basis=None,
                 drugs_excluded=None,
                 is_rollup=False,
                 posted_approved_rate=None,
                 posted_denied_rate=None,
                 posted_approved_after_appeal_rate=None,
                 posted_extension_rate=None):
        self.payer_id = _check_id(
            "payer_id", payer_id)
        self.program = _check_id("program", program)
        self.period = _check_id("period", period)
        if request_type not in REQUEST_TYPES:
            raise ValueError(
                "request_type must be one of %s"
                % ", ".join(REQUEST_TYPES))
        self.request_type = request_type
        self.contract_id = _check_optional_id(
            "contract_id", contract_id)
        label = "payer %s %s %s %s" % (
            payer_id, program, period, request_type)
        for field in COUNT_FIELDS:
            setattr(self, field, _check_count(
                label + " " + field,
                locals()[field]))
        self.decision_time_avg_days = _check_days(
            label + " decision_time_avg_days",
            decision_time_avg_days)
        self.decision_time_median_days = (
            _check_days(
                label + " decision_time_median_days",
                decision_time_median_days))
        self.members = _check_count(
            label + " members", members)
        if self.members is not None and (
                self.members == 0):
            raise ValueError(
                "%s members must be positive"
                % label)
        self.source_url = _check_optional_id(
            label + " source_url", source_url)
        if partial_denial_basis is not None and (
                partial_denial_basis
                not in PARTIAL_DENIAL_BASES):
            raise ValueError(
                "partial_denial_basis must be "
                "one of %s or None"
                % ", ".join(PARTIAL_DENIAL_BASES))
        self.partial_denial_basis = (
            partial_denial_basis)
        self.drugs_excluded = _check_optional_bool(
            label + " drugs_excluded", drugs_excluded)
        if not isinstance(is_rollup, bool):
            raise ValueError(
                "is_rollup must be a bool")
        self.is_rollup = is_rollup
        for field in POSTED_FIELDS:
            setattr(self, field, _check_rate(
                label + " " + field,
                locals()[field]))

    @property
    def row_id(self):
        return "%s/%s/%s/%s/%s%s" % (
            self.payer_id,
            self.contract_id or "-",
            self.program, self.period,
            self.request_type,
            "/rollup" if self.is_rollup else "")

    @property
    def denied(self):
        if self.denied_total is not None:
            return self.denied_total
        if (self.denied_full is not None
                and self.denied_partial is not None):
            return (self.denied_full
                    + self.denied_partial)
        return None

    @property
    def overturned(self):
        if self.overturned_total is not None:
            return self.overturned_total
        if (self.overturned_full is not None
                and self.overturned_partial
                is not None):
            return (self.overturned_full
                    + self.overturned_partial)
        return None

    @property
    def percentage_only(self):
        counts = [getattr(self, f)
                  for f in COUNT_FIELDS]
        posted = [getattr(self, f)
                  for f in POSTED_FIELDS]
        return (all(c is None for c in counts)
                and any(p is not None
                        for p in posted))

    def cohort_key(self):
        # Rows are directly comparable only
        # inside one cohort: same program,
        # period, request type, and definition
        # basis. Payer and contract are the
        # things being compared, so they are
        # not part of the key.
        return (self.program, self.period,
                self.request_type,
                self.partial_denial_basis,
                self.drugs_excluded)


def _as_row(row):
    if isinstance(row, PostingRow):
        return row
    if isinstance(row, dict):
        allowed = (
            "payer_id", "program", "period",
            "request_type", "contract_id",
            "decision_time_avg_days",
            "decision_time_median_days",
            "members", "source_url",
            "partial_denial_basis",
            "drugs_excluded", "is_rollup",
        ) + COUNT_FIELDS + POSTED_FIELDS
        unknown = sorted(set(row) - set(allowed))
        if unknown:
            raise ValueError(
                "unknown row fields: %s"
                % ", ".join(unknown))
        return PostingRow(**row)
    raise ValueError(
        "row must be a PostingRow or dict")


def _as_claimed(claimed):
    if claimed is None:
        return {}
    if not isinstance(claimed, dict):
        raise ValueError("claimed must be a dict")
    unknown = sorted(set(claimed) - set(CLAIM_KEYS))
    if unknown:
        raise ValueError(
            "unknown claimed fields: %s"
            % ", ".join(unknown))
    out = {}
    for key in sorted(claimed):
        value = claimed[key]
        if key in ("low_denial",
                   "most_denials_overturned",
                   "appeals_rarely_succeed",
                   "fast_decisions"):
            if not isinstance(value, bool):
                raise ValueError(
                    "claimed %s must be a bool" % key)
            out[key] = value
        elif key == "headline_label":
            out[key] = _check_id(
                "claimed headline_label", value)
        elif key == "denials_per_1000_members":
            value = _check_number(
                "claimed denials_per_1000_members",
                value)
            if value < 0.0:
                raise ValueError(
                    "claimed denials_per_1000_"
                    "members must be at least 0")
            out[key] = value
        elif key == "estimated_wrongful_denials":
            value = _check_number(
                "claimed estimated_wrongful_"
                "denials", value)
            if value < 0.0:
                raise ValueError(
                    "claimed estimated_wrongful_"
                    "denials must be at least 0")
            out[key] = value
        else:
            out[key] = _check_rate(
                "claimed " + key, value)
            if out[key] is None:
                raise ValueError(
                    "claimed %s must be a number"
                    % key)
    if "headline" in out and (
            "headline_label" not in out):
        raise ValueError(
            "claimed headline needs a "
            "headline_label: an unlabelled "
            "number cannot be checked for "
            "denominator conflation")
    if "headline_label" in out:
        label = out["headline_label"].strip(
            ).lower().replace(" ", "_").replace(
                "-", "_")
        if label not in HEADLINE_LABELS:
            raise ValueError(
                "unknown headline_label %s; known "
                "labels: %s"
                % (out["headline_label"],
                   ", ".join(sorted(
                       HEADLINE_LABELS))))
        out["headline_label"] = label
    return out


class OverturnLedgerRun(object):
    """One supplied posting set to audit.

    claimed is checked against the pooled
    canonical rows of the whole set, or of
    one payer when claim_payer_id is set.
    baseline_rows, where supplied, are the
    same contracts in an earlier period and
    are used only for the Simpson masking
    check; without them that check is None,
    never guessed.
    """

    def __init__(self, name, rows, claimed=None,
                 claim_payer_id=None,
                 baseline_rows=None,
                 synthetic=False):
        self.name = _check_id("name", name)
        if not isinstance(synthetic, bool):
            raise ValueError(
                "synthetic must be a bool")
        self.synthetic = synthetic
        self.rows = [_as_row(r) for r in rows]
        if not self.rows:
            raise ValueError("rows must not be empty")
        seen = set()
        for row in self.rows:
            key = (row.payer_id, row.contract_id,
                   row.program, row.period,
                   row.request_type, row.is_rollup)
            if key in seen:
                raise ValueError(
                    "duplicate row for %s"
                    % row.row_id)
            seen.add(key)
        self.claim_payer_id = _check_optional_id(
            "claim_payer_id", claim_payer_id)
        if self.claim_payer_id is not None and (
                self.claim_payer_id not in
                [r.payer_id for r in self.rows]):
            raise ValueError(
                "claim_payer_id %s has no rows"
                % self.claim_payer_id)
        self.baseline_rows = None
        if baseline_rows is not None:
            self.baseline_rows = [
                _as_row(r) for r in baseline_rows]
            if not self.baseline_rows:
                raise ValueError(
                    "baseline_rows must not be "
                    "empty when supplied")
        self.claimed = _as_claimed(claimed)


# The brief's name for the auditor; the run
# class above is the thing audited.
OverturnLedger = OverturnLedgerRun


def _as_run(run):
    if isinstance(run, OverturnLedgerRun):
        return run
    if isinstance(run, dict):
        allowed = ("name", "rows", "claimed",
                   "claim_payer_id",
                   "baseline_rows", "synthetic")
        unknown = sorted(set(run) - set(allowed))
        if unknown:
            raise ValueError(
                "unknown run fields: %s"
                % ", ".join(unknown))
        return OverturnLedgerRun(**run)
    raise ValueError(
        "run must be an OverturnLedgerRun "
        "or dict")


def _ratio(numerator, denominator):
    if numerator is None or denominator is None:
        return None
    if denominator == 0:
        return None
    return numerator / float(denominator)


def _wilson(successes, trials):
    """Wilson score interval, z=1.96.

    Stated plainly: the standard Wilson
    interval for a binomial proportion. It
    is a noise scale for a small denominator,
    not a correction for selection into
    appealing.
    """
    if successes is None or not trials:
        return None
    if successes < 0 or successes > trials:
        # Inconsistent counts block elsewhere;
        # no interval exists over them.
        return None
    p = successes / float(trials)
    z2 = WILSON_Z * WILSON_Z
    denom = 1.0 + z2 / trials
    centre = (p + z2 / (2.0 * trials)) / denom
    half = (WILSON_Z * math.sqrt(
        p * (1.0 - p) / trials
        + z2 / (4.0 * trials * trials)) / denom)
    return {
        "low": max(0.0, centre - half),
        "high": min(1.0, centre + half),
        "width": min(1.0, centre + half)
        - max(0.0, centre - half),
        "method": "Wilson score interval, "
                  "z=1.96",
    }


def _rates(counts):
    """Recompute every rate from counts.

    counts carries requests, approved, denied,
    appealed, overturned, extended_approved,
    and members, each an int or None. Any rate
    whose inputs are missing is None.
    """
    requests = counts.get("requests")
    approved = counts.get("approved")
    denied = counts.get("denied")
    appealed = counts.get("appealed")
    overturned = counts.get("overturned")
    extended = counts.get("extended_approved")
    members = counts.get("members")
    approved_after = None
    if approved is not None and (
            overturned is not None):
        approved_after = approved + overturned
    unappealed = None
    if denied is not None and (
            appealed is not None):
        unappealed = denied - appealed
    final_denied = None
    if denied is not None and (
            overturned is not None):
        final_denied = denied - overturned
    per_1000 = _ratio(denied, members)
    return {
        "denial_rate": _ratio(denied, requests),
        "approval_rate": _ratio(
            approved, requests),
        "approval_rate_after_appeal": _ratio(
            approved_after, requests),
        "appeal_rate": _ratio(appealed, denied),
        "overturn_rate_appealed": _ratio(
            overturned, appealed),
        "overturn_share_of_denials": _ratio(
            overturned, denied),
        "overturn_share_of_requests": _ratio(
            overturned, requests),
        "unappealed_denial_share": _ratio(
            unappealed, denied),
        "final_denial_rate_after_appeal": _ratio(
            final_denied, requests),
        "extension_share": _ratio(
            extended, requests),
        "denials_per_1000_members": (
            None if per_1000 is None
            else per_1000 * 1000.0),
    }


def _row_counts(row):
    return {
        "requests": row.requests,
        "approved": row.approved,
        "denied": row.denied,
        "appealed": row.appealed,
        "overturned": row.overturned,
        "extended_approved":
            row.extended_approved,
        "members": row.members,
    }


def _missing_fields(row, rates):
    """CMS-0057-F fields absent from one row.

    A field is present when counts recompute
    it or a posted rate carries it. The
    standard/expedited split is a group
    property and is checked separately.
    """
    missing = []
    if (rates["approval_rate"] is None
            and row.posted_approved_rate is None):
        missing.append("approved_pct")
    if (rates["denial_rate"] is None
            and row.posted_denied_rate is None):
        missing.append("denied_pct")
    if (rates["overturn_rate_appealed"] is None
            and row.posted_approved_after_appeal_rate
            is None):
        missing.append("approved_after_appeal_pct")
    if (rates["extension_share"] is None
            and row.posted_extension_rate is None):
        missing.append("extension_pct")
    if row.decision_time_avg_days is None:
        missing.append("decision_time_avg_days")
    if row.decision_time_median_days is None:
        missing.append(
            "decision_time_median_days")
    return missing


def _canonical_rows(rows):
    """Rows that enter the pooled totals.

    A rollup row is excluded when contract
    rows for the same payer, program, and
    period are supplied, and a combined row
    is excluded when its standard and
    expedited split is supplied for the same
    payer, contract, program, and period.
    Excluded rows are still audited on their
    own and named here with the reason.
    """
    canonical = []
    excluded = []
    for row in rows:
        reason = None
        if row.is_rollup:
            contracts = [
                r for r in rows
                if not r.is_rollup
                and r.contract_id is not None
                and r.payer_id == row.payer_id
                and r.program == row.program
                and r.period == row.period]
            if contracts:
                reason = (
                    "rollup excluded from pooled "
                    "totals: its contract rows "
                    "are supplied and counted "
                    "instead")
        if reason is None and (
                row.request_type == "combined"):
            split_types = set(
                r.request_type for r in rows
                if r.payer_id == row.payer_id
                and r.contract_id
                == row.contract_id
                and r.program == row.program
                and r.period == row.period
                and r.is_rollup == row.is_rollup)
            if split_types >= set(
                    ("standard", "expedited")):
                reason = (
                    "combined row excluded from "
                    "pooled totals: its standard "
                    "and expedited split is "
                    "supplied and counted instead")
        if reason is None:
            canonical.append(row)
        else:
            excluded.append({
                "row_id": row.row_id,
                "reason": reason,
            })
    return canonical, excluded


def _pooled(canonical):
    """Count-weighted totals over canonical rows.

    A pooled count exists only when every
    canonical row supplies it; a partial sum
    is reported under its own name with the
    number of rows behind it, never as the
    total. Members are counted once per
    payer/contract, because a standard row
    and an expedited row for one contract
    carry the same membership twice.
    """
    counts = {}
    measured = {}
    for field in ("requests", "approved",
                  "denied", "appealed",
                  "overturned",
                  "extended_approved"):
        values = [_row_counts(r)[field]
                  for r in canonical]
        present = [v for v in values
                   if v is not None]
        measured[field] = {
            "subtotal": (sum(present)
                         if present else None),
            "rows_supplying": len(present),
            "rows_total": len(values),
        }
        counts[field] = (
            sum(present)
            if len(present) == len(values)
            and values else None)
    member_groups = {}
    for row in canonical:
        key = (row.payer_id, row.contract_id)
        member_groups.setdefault(key, []).append(
            row.members)
    members = 0
    members_known = bool(member_groups)
    for key in sorted(member_groups,
                      key=lambda k: (k[0], k[1] or "")):
        values = member_groups[key]
        if any(v is None for v in values) or (
                len(set(values)) > 1):
            members_known = False
            break
        members += values[0]
    counts["members"] = (
        members if members_known else None)
    rates = _rates(counts)
    return {
        "counts": counts,
        "counts_measured": measured,
        "rates": rates,
        "rate_denominators":
            dict(RATE_DENOMINATORS),
        "row_ids": [r.row_id for r in canonical],
        # Refused by name, always. Appealed
        # denials are a selected subset, so
        # their overturn rate cannot sign a
        # count of wrongful denials among the
        # unappealed.
        "estimated_wrongful_denials": None,
        "wrongful_denial_rate": None,
        "wrongful_denial_refusal": (
            "refused: overturns among appealed "
            "denials are never extrapolated to "
            "unappealed denials, because "
            "appealed denials are a selected "
            "subset (KFF 2024: 11.5% of "
            "denials appealed)"),
        "overturn_rate_appealed_wilson": _wilson(
            counts["overturned"],
            counts["appealed"]),
        "denial_rate_wilson": _wilson(
            counts["denied"], counts["requests"]),
    }


def _rollup_checks(rows):
    checks = []
    for rollup in rows:
        if not rollup.is_rollup:
            continue
        contracts = [
            r for r in rows
            if not r.is_rollup
            and r.contract_id is not None
            and r.payer_id == rollup.payer_id
            and r.program == rollup.program
            and r.period == rollup.period
            and r.request_type
            == rollup.request_type
            and r.partial_denial_basis
            == rollup.partial_denial_basis
            and r.drugs_excluded
            == rollup.drugs_excluded]
        if not contracts:
            checks.append({
                "rollup_row_id": rollup.row_id,
                "contract_row_ids": [],
                "recomputed": None,
                "note": "no contract rows "
                        "supplied, so the rollup "
                        "cannot be recomputed",
            })
            continue
        pooled = _pooled(contracts)
        contract_rates = []
        for contract in contracts:
            rate = _rates(_row_counts(contract))[
                "denial_rate"]
            if rate is not None:
                contract_rates.append(rate)
        unweighted = (
            sum(contract_rates)
            / float(len(contract_rates))
            if contract_rates else None)
        checks.append({
            "rollup_row_id": rollup.row_id,
            "contract_row_ids": [
                r.row_id for r in contracts],
            "recomputed_counts":
                pooled["counts"],
            "recomputed_rates": pooled["rates"],
            "rollup_counts": _row_counts(rollup),
            "rollup_rates": _rates(
                _row_counts(rollup)),
            "unweighted_average_denial_rate":
                unweighted,
            "note": None,
        })
    return checks


def _combined_masking(rows):
    flags = []
    for combined in rows:
        if combined.request_type != "combined":
            continue
        siblings = {}
        for row in rows:
            if (row.payer_id == combined.payer_id
                    and row.contract_id
                    == combined.contract_id
                    and row.program
                    == combined.program
                    and row.period == combined.period
                    and row.is_rollup
                    == combined.is_rollup
                    and row.request_type in
                    ("standard", "expedited")):
                siblings[row.request_type] = row
        if "expedited" not in siblings:
            continue
        combined_rate = _rates(
            _row_counts(combined))["denial_rate"]
        expedited_rate = _rates(_row_counts(
            siblings["expedited"]))["denial_rate"]
        if combined_rate is None or (
                expedited_rate is None):
            continue
        if (expedited_rate - combined_rate
                >= MASKING_GAP
                and expedited_rate
                >= MASKING_RATIO * combined_rate):
            flags.append({
                "combined_row_id": combined.row_id,
                "expedited_row_id":
                    siblings["expedited"].row_id,
                "combined_denial_rate":
                    combined_rate,
                "expedited_denial_rate":
                    expedited_rate,
            })
    return flags


def _simpson(run):
    """Parent improves, most contracts worsen.

    Only where baseline rows are supplied;
    without them the answer is None. The
    parent rate is the count-weighted pool
    of the contracts in each period, so the
    masking is composition, not arithmetic.
    """
    if run.baseline_rows is None:
        return None
    current = {}
    for row in run.rows:
        if row.contract_id is not None and (
                not row.is_rollup):
            current[(row.payer_id, row.contract_id,
                     row.program, row.request_type,
                     row.partial_denial_basis,
                     row.drugs_excluded)] = row
    baseline = {}
    for row in run.baseline_rows:
        if row.contract_id is not None and (
                not row.is_rollup):
            baseline[(row.payer_id, row.contract_id,
                      row.program, row.request_type,
                      row.partial_denial_basis,
                      row.drugs_excluded)] = row
    matched = sorted(set(current) & set(baseline),
                     key=lambda k: (k[0], k[1]))
    if len(matched) < 2:
        return {
            "matched_contracts": len(matched),
            "masking": None,
            "note": "fewer than two contracts "
                    "match the baseline, so "
                    "masking is undefined",
        }
    worsened = []
    improved = []
    for key in matched:
        now = _rates(_row_counts(current[key]))[
            "denial_rate"]
        before = _rates(_row_counts(
            baseline[key]))["denial_rate"]
        if now is None or before is None:
            continue
        if now > before:
            worsened.append(current[key].row_id)
        elif now < before:
            improved.append(current[key].row_id)
    parent_now = _pooled(
        [current[k] for k in matched])["rates"][
            "denial_rate"]
    parent_before = _pooled(
        [baseline[k] for k in matched])["rates"][
            "denial_rate"]
    masking = None
    if parent_now is not None and (
            parent_before is not None):
        masking = (
            parent_now < parent_before
            and len(worsened) * 2 > len(matched))
    return {
        "matched_contracts": len(matched),
        "contracts_worsened": worsened,
        "contracts_improved": improved,
        "parent_denial_rate": parent_now,
        "parent_baseline_denial_rate":
            parent_before,
        "masking": masking,
        "note": None,
    }


def _stats(run):
    per_row = []
    for row in run.rows:
        counts = _row_counts(row)
        rates = _rates(counts)
        per_row.append({
            "row_id": row.row_id,
            "payer_id": row.payer_id,
            "contract_id": row.contract_id,
            "program": row.program,
            "period": row.period,
            "request_type": row.request_type,
            "is_rollup": row.is_rollup,
            "percentage_only":
                row.percentage_only,
            "counts": counts,
            "rates": rates,
            "rate_denominators":
                dict(RATE_DENOMINATORS),
            "posted": {
                field: getattr(row, field)
                for field in POSTED_FIELDS},
            "decision_time_avg_days":
                row.decision_time_avg_days,
            "decision_time_median_days":
                row.decision_time_median_days,
            "members": row.members,
            "source_url": row.source_url,
            "partial_denial_basis":
                row.partial_denial_basis,
            "drugs_excluded": row.drugs_excluded,
            "cohort_key": [
                str(v) for v in row.cohort_key()],
            "missing_required_fields":
                _missing_fields(row, rates),
            "overturn_rate_appealed_wilson":
                _wilson(counts["overturned"],
                        counts["appealed"]),
            "denial_rate_wilson": _wilson(
                counts["denied"],
                counts["requests"]),
        })
    canonical, excluded = _canonical_rows(run.rows)
    claim_rows = canonical
    if run.claim_payer_id is not None:
        claim_rows = [
            r for r in canonical
            if r.payer_id == run.claim_payer_id]
    # Pooling across programs, periods, or
    # definition bases would average unlike
    # postings, so the pooled claim scope is
    # undefined there. Standard plus expedited
    # rows of one posting pool legitimately:
    # that is the payer's overall rate.
    pool_bases = set(
        (r.program, r.period,
         r.partial_denial_basis, r.drugs_excluded)
        for r in claim_rows)
    pooled = _pooled(claim_rows)
    pooled_comparable = len(pool_bases) <= 1
    if not pooled_comparable:
        pooled["counts"] = dict(
            (k, None) for k in pooled["counts"])
        pooled["rates"] = dict(
            (k, None) for k in pooled["rates"])
        pooled["overturn_rate_appealed_wilson"] = (
            None)
        pooled["denial_rate_wilson"] = None
    pooled["comparable"] = pooled_comparable
    pooled["claim_payer_id"] = run.claim_payer_id
    cohorts = {}
    for row in canonical:
        key = "/".join(
            str(v) for v in row.cohort_key())
        cohorts.setdefault(key, []).append(row)
    cohort_stats = {}
    for key in sorted(cohorts):
        cohort_stats[key] = {
            "row_ids": [r.row_id
                        for r in cohorts[key]],
            "pooled": _pooled(cohorts[key]),
        }
    return {
        "row_count": len(run.rows),
        "per_row": per_row,
        "canonical_row_ids": [
            r.row_id for r in canonical],
        "excluded_from_pooled": excluded,
        "pooled": pooled,
        "cohorts": cohort_stats,
        "cohort_keys": sorted(set(
            "/".join(str(v) for v in r.cohort_key())
            for r in run.rows)),
        "rollups": _rollup_checks(run.rows),
        "combined_masking":
            _combined_masking(run.rows),
        "simpson": _simpson(run),
    }


def _row_blocks_reviews(run, stats, blocks,
                        reviews):
    by_id = dict((r.row_id, r) for r in run.rows)
    for entry in stats["per_row"]:
        row = by_id[entry["row_id"]]
        counts = entry["counts"]
        rates = entry["rates"]
        rid = entry["row_id"]
        denied = counts["denied"]
        overturned = counts["overturned"]
        # Parts against totals.
        if (row.denied_total is not None
                and row.denied_full is not None
                and row.denied_partial is not None
                and row.denied_full
                + row.denied_partial
                != row.denied_total):
            blocks.append(
                "%s: denied_full %d plus "
                "denied_partial %d is %d, not "
                "denied_total %d"
                % (rid, row.denied_full,
                   row.denied_partial,
                   row.denied_full
                   + row.denied_partial,
                   row.denied_total))
        if (row.overturned_total is not None
                and row.overturned_full is not None
                and row.overturned_partial
                is not None
                and row.overturned_full
                + row.overturned_partial
                != row.overturned_total):
            blocks.append(
                "%s: overturned_full %d plus "
                "overturned_partial %d is %d, "
                "not overturned_total %d"
                % (rid, row.overturned_full,
                   row.overturned_partial,
                   row.overturned_full
                   + row.overturned_partial,
                   row.overturned_total))
        # Impossible orderings. Each names the
        # denominator it violates.
        if (overturned is not None
                and row.appealed is not None
                and overturned > row.appealed):
            blocks.append(
                "%s: overturned %d exceeds "
                "appealed %d: more appeals "
                "succeeded than were filed"
                % (rid, overturned, row.appealed))
        if (row.appealed is not None
                and denied is not None
                and row.appealed > denied):
            blocks.append(
                "%s: appealed %d exceeds denied "
                "%d: more denials were appealed "
                "than were issued"
                % (rid, row.appealed, denied))
        if (denied is not None
                and row.requests is not None
                and denied > row.requests):
            blocks.append(
                "%s: denied %d exceeds requests "
                "%d" % (rid, denied, row.requests))
        if (row.approved is not None
                and denied is not None
                and row.requests is not None):
            total = row.approved + denied
            tolerance = max(
                1.0, MAX_OVERCOUNT_SHARE
                * row.requests)
            if total - row.requests > tolerance:
                blocks.append(
                    "%s: approved %d plus denied "
                    "%d is %d, exceeding "
                    "requests %d by more than "
                    "the %.1f tolerance"
                    % (rid, row.approved, denied,
                       total, row.requests,
                       tolerance))
            elif (row.requests - total
                    > max(1.0, 0.05 * row.requests)):
                reviews.append(
                    "%s: approved %d plus denied "
                    "%d leaves %d of %d requests "
                    "unexplained (pending, "
                    "withdrawn, or unposted); the "
                    "posting does not say"
                    % (rid, row.approved, denied,
                       row.requests - total,
                       row.requests))
        if (row.extended_approved is not None
                and row.approved is not None
                and row.extended_approved
                > row.approved):
            blocks.append(
                "%s: extended_approved %d "
                "exceeds approved %d: extended "
                "approvals are a subset of "
                "approvals"
                % (rid, row.extended_approved,
                   row.approved))
        # Posted percentages against counts.
        posted_checks = (
            ("posted_approved_rate",
             rates["approval_rate"],
             "approved/requests"),
            ("posted_denied_rate",
             rates["denial_rate"],
             "denied/requests"),
            ("posted_extension_rate",
             rates["extension_share"],
             "extended_approved/requests"),
        )
        for field, measured, denominator in (
                posted_checks):
            posted = getattr(row, field)
            if posted is None or measured is None:
                continue
            if abs(posted - measured) > (
                    MAX_POSTED_GAP):
                blocks.append(
                    "%s: %s %.4f but counts "
                    "recompute %.4f on %s: gap "
                    "over the %.3f rounding "
                    "tolerance"
                    % (rid, field, posted, measured,
                       denominator, MAX_POSTED_GAP))
        posted_after = (
            row.posted_approved_after_appeal_rate)
        if posted_after is not None:
            candidates = (
                ("overturned/appealed",
                 rates["overturn_rate_appealed"]),
                ("overturned/denied",
                 rates["overturn_share_of_denials"]),
                ("overturned/requests",
                 rates["overturn_share_of_requests"]),
            )
            known = [(name, value)
                     for name, value in candidates
                     if value is not None]
            if known and not any(
                    abs(posted_after - value)
                    <= MAX_POSTED_GAP
                    for name, value in known):
                blocks.append(
                    "%s: posted approved-after-"
                    "appeal rate %.4f matches no "
                    "denominator recomputed from "
                    "counts (%s): the posted "
                    "percentage is inconsistent "
                    "with its own counts"
                    % (rid, posted_after,
                       ", ".join(
                           "%s %.4f" % (name, value)
                           for name, value
                           in known)))
        # Missing core counts and required
        # fields. Rates needing them are None.
        core = ("requests", "approved", "denied",
                "appealed", "overturned",
                "extended_approved")
        missing_core = [f for f in core
                        if counts[f] is None]
        if row.percentage_only:
            reviews.append(
                "%s: percentage-only posting, no "
                "counts supplied: count-based "
                "rates are None and cannot be "
                "recomputed, pooled, or signed "
                "from posted percentages alone"
                % rid)
        elif missing_core:
            reviews.append(
                "%s: core denominator counts "
                "missing (%s): every rate "
                "needing them is None, not zero"
                % (rid, ", ".join(missing_core)))
        if entry["missing_required_fields"]:
            reviews.append(
                "%s: missing required CMS-0057-F "
                "fields (%s)"
                % (rid, ", ".join(
                    entry[
                        "missing_required_fields"])))
        if row.partial_denial_basis is None or (
                row.drugs_excluded is None):
            reviews.append(
                "%s: definition basis unproven "
                "(partial_denial_basis %s, "
                "drugs_excluded %s): comparability "
                "with other postings cannot be "
                "signed"
                % (rid, row.partial_denial_basis,
                   row.drugs_excluded))
        # Small denominators.
        if (row.appealed is not None
                and 0 < row.appealed
                < MIN_APPEALED_FOR_STABLE_RATE):
            interval = entry[
                "overturn_rate_appealed_wilson"]
            reviews.append(
                "%s: appealed count %d below %d: "
                "overturn rate %.4f is unstable "
                "(Wilson interval %.4f to %.4f)"
                % (rid, row.appealed,
                   MIN_APPEALED_FOR_STABLE_RATE,
                   rates["overturn_rate_appealed"]
                   or 0.0,
                   interval["low"] if interval
                   else 0.0,
                   interval["high"] if interval
                   else 0.0))
        if (denied is not None
                and 0 < denied
                < MIN_DENIED_FOR_STABLE_RATE
                and row.appealed is not None):
            reviews.append(
                "%s: denied count %d below %d: "
                "appeal rate is unstable at "
                "this denominator"
                % (rid, denied,
                   MIN_DENIED_FOR_STABLE_RATE))
        # Decision times.
        avg = row.decision_time_avg_days
        median = row.decision_time_median_days
        if median is not None and (
                median > MAX_SANE_MEDIAN_DAYS):
            reviews.append(
                "%s: median decision time %.2f "
                "days over the %.0f-day sanity "
                "bound: a human should look at "
                "this posting"
                % (rid, median,
                   MAX_SANE_MEDIAN_DAYS))
        if avg is not None and median:
            ratio = max(avg / median,
                        median / avg) if avg else None
            if ratio is not None and (
                    ratio > MAX_AVG_MEDIAN_RATIO):
                reviews.append(
                    "%s: average decision time "
                    "%.2f days and median %.2f "
                    "days differ by a factor of "
                    "%.1f, over %.0f: wildly "
                    "inconsistent for one request "
                    "stream"
                    % (rid, avg, median, ratio,
                       MAX_AVG_MEDIAN_RATIO))
        timeframe = None
        if row.request_type == "standard":
            timeframe = STANDARD_TIMEFRAME_DAYS
        elif row.request_type == "expedited":
            timeframe = EXPEDITED_TIMEFRAME_DAYS
        if timeframe is not None:
            for label, value in (
                    ("average", avg),
                    ("median", median)):
                if value is not None and (
                        value > timeframe):
                    reviews.append(
                        "%s: %s decision time %.2f "
                        "days exceeds the %.0f-day "
                        "CMS-0057-F %s timeframe"
                        % (rid, label, value,
                           timeframe,
                           row.request_type))
    # Standard/expedited split per posting
    # group. Rollup rows are exempt; their
    # contract groups carry the split check.
    groups = {}
    for row in run.rows:
        if row.is_rollup:
            continue
        key = (row.payer_id, row.contract_id,
               row.program, row.period)
        groups.setdefault(key, set()).add(
            row.request_type)
    for key in sorted(groups,
                      key=lambda k: (k[0], k[1] or "",
                                     k[2], k[3])):
        types = groups[key]
        if not types >= set(
                ("standard", "expedited")):
            reviews.append(
                "%s/%s/%s/%s: missing required "
                "CMS-0057-F standard and "
                "expedited split (supplied: %s); "
                "a combined or single-type row "
                "cannot sign the other type's "
                "rate"
                % (key[0], key[1] or "-", key[2],
                   key[3],
                   ", ".join(sorted(types))))


def _set_blocks_reviews(run, stats, blocks,
                        reviews):
    # Standard plus expedited rows of one
    # posting are expected and comparable as a
    # set; what reviews is a set spanning
    # programs, periods, or definition bases.
    bases = sorted(set(
        "/".join(str(v) for v in (
            r.program, r.period,
            r.partial_denial_basis,
            r.drugs_excluded))
        for r in run.rows))
    if len(bases) > 1:
        reviews.append(
            "posting set spans %d definition "
            "bases (%s): rows across programs, "
            "periods, or definition bases are "
            "not directly comparable, and "
            "ranking across them is refused"
            % (len(bases), "; ".join(bases)))
    if not stats["pooled"]["comparable"]:
        reviews.append(
            "pooled rates undefined: the claim "
            "scope spans multiple programs, "
            "periods, or definition bases, so "
            "no single pooled rate signs")
    for check in stats["rollups"]:
        if check["note"] is not None:
            reviews.append(
                "%s: %s" % (check["rollup_row_id"],
                            check["note"]))
            continue
        recomputed = check["recomputed_counts"]
        rollup_counts = check["rollup_counts"]
        for field in ("requests", "approved",
                      "denied", "appealed",
                      "overturned",
                      "extended_approved"):
            mine = rollup_counts[field]
            theirs = recomputed[field]
            if mine is None or theirs is None:
                continue
            tolerance = max(
                1.0, MAX_ROLLUP_GAP
                * max(mine, theirs, 1))
            if abs(mine - theirs) > tolerance:
                blocks.append(
                    "%s: rollup %s %d but its "
                    "contract rows sum to %d "
                    "(count-weighted): the parent "
                    "posting does not recompute "
                    "from its contracts"
                    % (check["rollup_row_id"],
                       field, mine, theirs))
        rollup_rate = check["rollup_rates"][
            "denial_rate"]
        weighted = check["recomputed_rates"][
            "denial_rate"]
        unweighted = check[
            "unweighted_average_denial_rate"]
        if (rollup_rate is not None
                and weighted is not None
                and unweighted is not None
                and abs(rollup_rate - unweighted)
                <= MAX_ROLLUP_GAP
                and abs(rollup_rate - weighted)
                > MAX_ROLLUP_GAP):
            blocks.append(
                "unweighted-average-of-percentages "
                "rollup: %s denial rate %.4f "
                "matches the simple average of "
                "contract denial rates %.4f, not "
                "the count-weighted rate %.4f "
                "(denied/requests over summed "
                "counts); a small contract "
                "cannot weigh as much as a large "
                "one"
                % (check["rollup_row_id"],
                   rollup_rate, unweighted,
                   weighted))
    for flag in stats["combined_masking"]:
        reviews.append(
            "combined row masks expedited "
            "denials: %s combined denial rate "
            "%.4f (denied/requests) sits over "
            "expedited denial rate %.4f in %s; "
            "the combined headline understates "
            "the expedited stream, though the "
            "counts themselves are consistent, "
            "so this reviews rather than blocks"
            % (flag["combined_row_id"],
               flag["combined_denial_rate"],
               flag["expedited_denial_rate"],
               flag["expedited_row_id"]))
    simpson = stats["simpson"]
    if simpson is not None and (
            simpson.get("masking")):
        reviews.append(
            "Simpson-style masking: parent "
            "denial rate improves from %.4f to "
            "%.4f while %d of %d contracts "
            "worsen against the baseline "
            "period; the improvement is "
            "composition, not contract-level "
            "performance"
            % (simpson[
                   "parent_baseline_denial_rate"],
               simpson["parent_denial_rate"],
               len(simpson["contracts_worsened"]),
               simpson["matched_contracts"]))


def _conflation_note(promised, claimed_value,
                     rates):
    for alternate in CONFLATION_ALTERNATES.get(
            promised, ()):
        other = rates.get(alternate)
        if other is not None and abs(
                claimed_value - other) <= (
                MAX_CLAIM_GAP):
            return alternate
    return None


def _claim_checks(run, stats, blocks, reviews):
    claimed = run.claimed
    pooled = stats["pooled"]
    rates = pooled["rates"]
    canonical_ids = set(stats["canonical_row_ids"])
    claim_rows = [
        r for r in run.rows
        if r.row_id in canonical_ids
        and (run.claim_payer_id is None
             or r.payer_id == run.claim_payer_id)]
    percentage_only = bool(claim_rows) and all(
        r.percentage_only for r in claim_rows)
    for key in sorted(claimed):
        if key in ("headline", "headline_label",
                    "low_denial",
                    "low_denial_threshold",
                    "most_denials_overturned",
                    "appeals_rarely_succeed",
                    "fast_decisions"):
            continue
        if key in REFUSED_CLAIMS:
            blocks.append(
                "claimed %s %.4f refused by "
                "name: overturns among appealed "
                "denials are never extrapolated "
                "to unappealed denials, because "
                "appealed denials are a selected "
                "subset (KFF 2024: 11.5%% of "
                "denials appealed, 80.7%% of "
                "appeals overturned); the "
                "quantity is None in this "
                "receipt, not estimated"
                % (key, claimed[key]))
            continue
        promised = CLAIM_ALIASES.get(key, key)
        value = rates.get(promised)
        tolerance = (
            0.5 if key
            == "denials_per_1000_members"
            else MAX_CLAIM_GAP)
        if value is None:
            # A posted percentage can carry a
            # denial or approval headline, at
            # review strength. It cannot carry a
            # count-based claim: no denominator
            # count exists to sign it.
            posted_field = {
                "denial_rate":
                    "posted_denied_rate",
                "approval_rate":
                    "posted_approved_rate",
                "extension_share":
                    "posted_extension_rate",
            }.get(promised)
            posted_values = [
                getattr(r, posted_field)
                for r in claim_rows
                if posted_field is not None
                and getattr(r, posted_field)
                is not None]
            if (percentage_only and posted_values
                    and len(posted_values) == 1):
                if abs(claimed[key]
                       - posted_values[0]) <= (
                        MAX_POSTED_GAP):
                    reviews.append(
                        "claimed %s %.4f matches "
                        "the posted percentage "
                        "%.4f, but the posting is "
                        "percentage-only: no counts "
                        "recompute it, so the claim "
                        "signs at review strength "
                        "only"
                        % (key, claimed[key],
                           posted_values[0]))
                else:
                    blocks.append(
                        "claimed %s %.4f but the "
                        "posted percentage is "
                        "%.4f, and no counts exist "
                        "to recompute it"
                        % (key, claimed[key],
                           posted_values[0]))
            else:
                blocks.append(
                    "claimed %s %.4f but the "
                    "quantity is undefined over "
                    "this posting set (%s counts "
                    "missing or incomparable, not "
                    "zero)%s"
                    % (key, claimed[key],
                       RATE_DENOMINATORS.get(
                           promised, promised),
                       "; a percentage-only posting "
                       "cannot sign a count-based "
                       "claim"
                       if percentage_only else ""))
            continue
        if abs(claimed[key] - value) <= tolerance:
            continue
        alternate = _conflation_note(
            promised, claimed[key], rates)
        if alternate is not None:
            blocks.append(
                "denominator conflation: claimed "
                "%s %.4f matches %s (%.4f on %s) "
                "within %.3f but measured %s is "
                "%.4f on %s: the advertised "
                "quantity is not the measured one"
                % (key, claimed[key], alternate,
                   rates[alternate],
                   RATE_DENOMINATORS[alternate],
                   MAX_CLAIM_GAP, promised, value,
                   RATE_DENOMINATORS[promised]))
        else:
            blocks.append(
                "claimed %s %.4f but measured "
                "%s %.4f on %s: gap %.4f over "
                "%.3f"
                % (key, claimed[key], promised,
                   value,
                   RATE_DENOMINATORS[promised],
                   abs(claimed[key] - value),
                   tolerance))
    if claimed.get("low_denial"):
        threshold = claimed.get(
            "low_denial_threshold",
            DEFAULT_LOW_DENIAL_THRESHOLD)
        value = rates["denial_rate"]
        if value is None:
            blocks.append(
                "claimed low_denial but denial "
                "rate (denied/requests) is "
                "undefined over this posting set")
        elif value > threshold:
            blocks.append(
                "claimed low_denial but measured "
                "denial rate %.4f on "
                "denied/requests is over the "
                "%.4f threshold"
                % (value, threshold))
    if claimed.get("most_denials_overturned"):
        share = rates["overturn_share_of_denials"]
        appealed_rate = rates[
            "overturn_rate_appealed"]
        if share is None:
            blocks.append(
                "claimed most_denials_overturned "
                "but overturned/denied is "
                "undefined over this posting set")
        elif share <= 0.5:
            blocks.append(
                "claimed most_denials_overturned "
                "but overturned/denied is %.4f, "
                "not over half; the overturn "
                "rate on appealed is %s, and "
                "that denominator cannot sign a "
                "claim about all denials"
                % (share,
                   "%.4f" % appealed_rate
                   if appealed_rate is not None
                   else "undefined"))
    if claimed.get("appeals_rarely_succeed"):
        value = rates["overturn_rate_appealed"]
        if value is None:
            blocks.append(
                "claimed appeals_rarely_succeed "
                "but overturned/appealed is "
                "undefined over this posting set")
        elif value > MAX_RARELY_SUCCEED_RATE:
            blocks.append(
                "claimed appeals_rarely_succeed "
                "but overturned/appealed is "
                "%.4f, over the %.2f bar"
                % (value, MAX_RARELY_SUCCEED_RATE))
    if claimed.get("fast_decisions"):
        problems = []
        seen_types = set()
        for row in claim_rows:
            if row.request_type == "combined":
                continue
            seen_types.add(row.request_type)
            timeframe = (
                STANDARD_TIMEFRAME_DAYS
                if row.request_type == "standard"
                else EXPEDITED_TIMEFRAME_DAYS)
            for label, value in (
                    ("average",
                     row.decision_time_avg_days),
                    ("median",
                     row.decision_time_median_days)):
                if value is None:
                    problems.append(
                        "%s %s decision time "
                        "missing"
                        % (row.row_id, label))
                elif value > timeframe:
                    problems.append(
                        "%s %s decision time %.2f "
                        "days over the %.0f-day "
                        "%s timeframe"
                        % (row.row_id, label, value,
                           timeframe,
                           row.request_type))
        if seen_types != set(
                ("standard", "expedited")):
            problems.append(
                "standard and expedited split "
                "not both supplied (supplied: "
                "%s), so both CMS-0057-F "
                "timeframes cannot be signed"
                % (", ".join(sorted(seen_types))
                   or "none"))
        if problems:
            blocks.append(
                "claimed fast_decisions but %s"
                % "; ".join(problems))
    if "headline" in claimed:
        label = claimed["headline_label"]
        promised = HEADLINE_LABELS[label]
        headline = claimed["headline"]
        value = rates.get(promised)
        if value is None:
            blocks.append(
                "headline %.4f labelled %s but "
                "%s (%s) is undefined over this "
                "posting set"
                % (headline, label, promised,
                   RATE_DENOMINATORS[promised]))
            return
        if abs(headline - value) <= MAX_CLAIM_GAP:
            return
        alternate = _conflation_note(
            promised, headline, rates)
        if alternate is not None:
            blocks.append(
                "denominator conflation: "
                "headline %.4f labelled %s "
                "matches %s (%.4f on %s) within "
                "%.3f but measured %s is %.4f "
                "on %s: the advertised quantity "
                "is not the measured one"
                % (headline, label, alternate,
                   rates[alternate],
                   RATE_DENOMINATORS[alternate],
                   MAX_CLAIM_GAP, promised, value,
                   RATE_DENOMINATORS[promised]))
        else:
            blocks.append(
                "headline %.4f labelled %s but "
                "measured %s is %.4f on %s: gap "
                "%.4f over %.3f"
                % (headline, label, promised,
                   value,
                   RATE_DENOMINATORS[promised],
                   abs(headline - value),
                   MAX_CLAIM_GAP))


def audit_run(run):
    """Score one run and return the receipt.

    Verdict is BLOCK when any block fires,
    else REVIEW when any review fires, else
    READY. Blocks and reviews are plain
    strings naming the rows, counts, and
    denominators behind them, so a reader
    can re-check every line against the
    supplied posting set.
    """
    run = _as_run(run)
    stats = _stats(run)
    blocks = []
    reviews = []
    _row_blocks_reviews(run, stats, blocks,
                        reviews)
    _set_blocks_reviews(run, stats, blocks,
                        reviews)
    _claim_checks(run, stats, blocks, reviews)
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
        "claimed": dict(run.claimed),
        "claim_payer_id": run.claim_payer_id,
        "stats": stats,
        "blocks": blocks,
        "reviews": reviews,
        "prior_art": PRIOR_ART_REGISTRY,
    }


def _run_signature(run):
    # Comparable runs post the same programs,
    # periods, request types, and definition
    # bases. Payer identity is what a
    # comparison is about, so it is excluded.
    return tuple(sorted(set(
        r.cohort_key() for r in run.rows)))


def compare_runs(runs, baseline=None):
    """Delta each run against a baseline run.

    Deltas are withheld when the runs do not
    match on program, period, request type,
    and definition basis: a denial rate over
    one program minus a denial rate over
    another is a cohort difference wearing a
    performance costume.
    """
    runs = [_as_run(r) for r in runs]
    if not runs:
        return []
    base = (_as_run(baseline)
            if baseline is not None else runs[0])
    base_receipt = audit_run(base)
    base_sig = _run_signature(base)
    out = []
    for run in runs:
        receipt = audit_run(run)
        comparable = _run_signature(run) == base_sig
        entry = {
            "name": run.name,
            "verdict": receipt["verdict"],
            "baseline": base.name,
            "comparable": comparable,
            "cohort_match": comparable,
            "deltas": None,
            "refusal": None,
        }
        if comparable:
            deltas = {}
            for key in (
                    "denial_rate", "approval_rate",
                    "appeal_rate",
                    "overturn_rate_appealed",
                    "overturn_share_of_denials",
                    "final_denial_rate_after_appeal",
                    "extension_share"):
                mine = receipt["stats"]["pooled"][
                    "rates"][key]
                theirs = base_receipt["stats"][
                    "pooled"]["rates"][key]
                deltas[key] = (
                    None if mine is None
                    or theirs is None
                    else mine - theirs)
            entry["deltas"] = deltas
        else:
            entry["refusal"] = (
                "cross-basis comparison refused: "
                "cohorts %s do not match "
                "baseline cohorts %s on program, "
                "period, request type, or "
                "definition basis"
                % (sorted(set(
                    "/".join(str(v) for v in k)
                    for k in _run_signature(run))),
                   sorted(set(
                    "/".join(str(v) for v in k)
                    for k in base_sig))))
        out.append(entry)
    return out


def rank_rows(rows, metric="denial_rate"):
    """Rank rows inside one compatible cohort.

    Ranking across programs, periods, request
    types, or definition bases is refused by
    name with verdict BLOCK and no ranked
    list, because the order would be decided
    by the basis, not the payer. Denial-side
    metrics rank ascending, overturn metrics
    descending. Rows whose metric is None are
    excluded and named, never ranked as zero.
    """
    rows = [_as_row(r) for r in rows]
    if metric not in RATE_DENOMINATORS:
        raise ValueError(
            "unknown metric %s; known metrics: %s"
            % (metric, ", ".join(
                sorted(RATE_DENOMINATORS))))
    if not rows:
        return {
            "verdict": "BLOCK",
            "metric": metric,
            "ranked": [],
            "excluded": [],
            "blocks": ["no rows supplied to rank"],
            "reviews": [],
        }
    blocks = []
    reviews = []
    cohorts = sorted(set(
        "/".join(str(v) for v in r.cohort_key())
        for r in rows))
    if len(cohorts) > 1:
        blocks.append(
            "cross-basis ranking refused: rows "
            "span %d cohorts (%s) across "
            "program, period, request type, or "
            "definition basis; ranking is signed "
            "only within one compatible cohort"
            % (len(cohorts), "; ".join(cohorts)))
    rollup_payers = set(
        r.payer_id for r in rows if r.is_rollup)
    contract_payers = set(
        r.payer_id for r in rows
        if r.contract_id is not None
        and not r.is_rollup)
    if rollup_payers & contract_payers:
        blocks.append(
            "ranking refused: rollup rows and "
            "their own contract rows for %s are "
            "not peers and cannot rank against "
            "each other"
            % ", ".join(sorted(
                rollup_payers & contract_payers)))
    if any(r.partial_denial_basis is None
           or r.drugs_excluded is None
           for r in rows):
        reviews.append(
            "definition basis unproven on at "
            "least one row: ranking proceeds "
            "inside the cohort but comparability "
            "is not signed")
    ranked = []
    excluded = []
    for row in rows:
        value = _rates(_row_counts(row))[metric]
        if value is None:
            excluded.append({
                "row_id": row.row_id,
                "reason": "%s undefined on %s "
                          "(counts missing)"
                          % (metric,
                             RATE_DENOMINATORS[
                                 metric]),
            })
        else:
            ranked.append({
                "row_id": row.row_id,
                "payer_id": row.payer_id,
                "contract_id": row.contract_id,
                metric: value,
                "denominator":
                    RATE_DENOMINATORS[metric],
            })
    descending = metric.startswith("overturn")
    ranked.sort(key=lambda e: (
        -e[metric] if descending else e[metric],
        e["row_id"]))
    if blocks:
        ranked = []
        verdict = "BLOCK"
    elif reviews or excluded:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    return {
        "verdict": verdict,
        "metric": metric,
        "cohorts": cohorts,
        "ranked": ranked,
        "excluded": excluded,
        "blocks": blocks,
        "reviews": reviews,
    }


def rank_by_denial_rate(runs=None):
    """Rank runs by pooled denial rate.

    Runs whose cohorts do not match are not
    ranked together: the refusal is returned
    by name instead of an order. With no runs
    supplied the reference runs are used,
    which span several cohorts and are
    refused, by design.
    """
    if runs is None:
        runs = reference_runs()
    runs = [_as_run(r) for r in runs]
    if not runs:
        return {
            "verdict": "BLOCK",
            "metric": "denial_rate",
            "ranked": [],
            "blocks": ["no runs supplied to rank"],
            "reviews": [],
        }
    signatures = set(_run_signature(r)
                     for r in runs)
    if len(signatures) > 1:
        return {
            "verdict": "BLOCK",
            "metric": "denial_rate",
            "ranked": [],
            "blocks": [
                "cross-basis ranking refused: "
                "runs span %d cohort signatures "
                "across program, period, request "
                "type, or definition basis; "
                "ranking is signed only within "
                "one compatible cohort"
                % len(signatures)],
            "reviews": [],
        }
    receipts = [audit_run(r) for r in runs]
    ranked = []
    excluded = []
    for receipt in receipts:
        value = receipt["stats"]["pooled"][
            "rates"]["denial_rate"]
        if value is None:
            excluded.append({
                "name": receipt["name"],
                "reason": "denial_rate undefined "
                          "on denied/requests",
            })
        else:
            ranked.append({
                "name": receipt["name"],
                "verdict": receipt["verdict"],
                "denial_rate": value,
                "denominator":
                    RATE_DENOMINATORS["denial_rate"],
            })
    ranked.sort(key=lambda e: (
        e["denial_rate"], e["name"]))
    return {
        "verdict": "REVIEW" if excluded
        else "READY",
        "metric": "denial_rate",
        "ranked": ranked,
        "excluded": excluded,
        "blocks": [],
        "reviews": [],
    }


def _split_rows(payer_id, program="medicare_advantage",
                period="2025",
                partial_denial_basis="denial",
                drugs_excluded=True,
                members=500000):
    """Standard and expedited rows, KFF-shaped.

    Standard: 100,000 requests, 8,000 denied
    (8.0%), 920 appealed (11.5% of denied),
    736 overturned (80.0% of appealed).
    Expedited: 10,000 requests, 1,000 denied
    (10.0%), 115 appealed, 92 overturned.
    Pooled by hand: 110,000 requests, 9,000
    denied, 1,035 appealed, 828 overturned.
    """
    return [
        PostingRow(
            payer_id, program, period,
            request_type="standard",
            requests=100000, approved=92000,
            denied_full=6000, denied_partial=2000,
            appealed=920,
            overturned_full=600,
            overturned_partial=136,
            extended_approved=3000,
            decision_time_avg_days=3.0,
            decision_time_median_days=2.0,
            members=members,
            partial_denial_basis=
            partial_denial_basis,
            drugs_excluded=drugs_excluded),
        PostingRow(
            payer_id, program, period,
            request_type="expedited",
            requests=10000, approved=9000,
            denied_full=800, denied_partial=200,
            appealed=115,
            overturned_full=75,
            overturned_partial=17,
            extended_approved=200,
            decision_time_avg_days=1.2,
            decision_time_median_days=1.0,
            members=members,
            partial_denial_basis=
            partial_denial_basis,
            drugs_excluded=drugs_excluded),
    ]


def reference_runs():
    """Deterministic synthetic reference runs.

    Invented payers, round counts, labelled
    synthetic. Magnitudes mirror the KFF 2024
    rates credited above; no row measures a
    real payer.
    """
    runs = []

    # Clean posting: split supplied, every
    # required field present, claims honest.
    # Pooled denial 9000/110000, overturn
    # 828/1035 = 0.80 on appealed.
    runs.append(OverturnLedgerRun(
        "clean_posting",
        _split_rows("invented_alpha"),
        claimed={
            "denial_rate": 0.0818,
            "overturn_rate": 0.80,
            "low_denial": True,
            "fast_decisions": True,
        },
        synthetic=True))

    # High overturn, low appeal: 80% of appeals
    # succeed but only 828 of 9,000 denials
    # (9.2%) were overturned, so most denials
    # were not overturned. The claim blocks.
    runs.append(OverturnLedgerRun(
        "high_overturn_low_appeal",
        _split_rows("invented_beta"),
        claimed={"most_denials_overturned": True},
        synthetic=True))

    # Denominator conflation headline: 0.092
    # is overturned/denied, labelled as the
    # overturn rate, which is 0.80 on appealed.
    runs.append(OverturnLedgerRun(
        "denominator_conflation_headline",
        _split_rows("invented_gamma"),
        claimed={
            "headline": 0.092,
            "headline_label": "overturn_rate",
        },
        synthetic=True))

    # Inconsistent counts: more overturns than
    # appeals filed.
    rows = _split_rows("invented_delta")
    rows[0].overturned_full = 1000
    runs.append(OverturnLedgerRun(
        "inconsistent_counts", rows,
        synthetic=True))

    # Missing required fields: one combined
    # row, no appeal counts, no extension, no
    # decision times, no definition basis.
    runs.append(OverturnLedgerRun(
        "missing_required_fields",
        [PostingRow(
            "invented_epsilon",
            "medicare_advantage", "2025",
            request_type="combined",
            requests=50000, approved=46000,
            denied_total=4000)],
        synthetic=True))

    # Percentage-only posting: posted rates and
    # decision times, no counts at all.
    runs.append(OverturnLedgerRun(
        "percentage_only_posting",
        [PostingRow(
            "invented_zeta",
            "medicare_advantage", "2025",
            request_type="standard",
            decision_time_avg_days=3.0,
            decision_time_median_days=2.0,
            partial_denial_basis="denial",
            drugs_excluded=True,
            posted_approved_rate=0.92,
            posted_denied_rate=0.08,
            posted_approved_after_appeal_rate=0.80,
            posted_extension_rate=0.03),
         PostingRow(
             "invented_zeta",
             "medicare_advantage", "2025",
             request_type="expedited",
             decision_time_avg_days=1.2,
             decision_time_median_days=1.0,
             partial_denial_basis="denial",
             drugs_excluded=True,
             posted_approved_rate=0.90,
             posted_denied_rate=0.10,
             posted_approved_after_appeal_rate=0.80,
             posted_extension_rate=0.02)],
        synthetic=True))

    # Rollup as average of percentages:
    # contract A denies 5,000 of 100,000 (5%),
    # contract B denies 2,000 of 10,000 (20%).
    # Count-weighted parent denial is
    # 7,000/110,000 = 6.36%; the posted parent
    # carries 13,750 denied, 12.5%, the simple
    # average of 5% and 20%.
    runs.append(OverturnLedgerRun(
        "rollup_average_of_percents",
        [PostingRow(
            "invented_eta", "medicare_advantage",
            "2025", request_type="standard",
            contract_id="contract_a",
            requests=100000, approved=95000,
            denied_total=5000, appealed=575,
            overturned_total=460,
            extended_approved=2000,
            decision_time_avg_days=3.0,
            decision_time_median_days=2.0,
            members=400000,
            partial_denial_basis="denial",
            drugs_excluded=True),
         PostingRow(
             "invented_eta", "medicare_advantage",
             "2025", request_type="standard",
             contract_id="contract_b",
             requests=10000, approved=8000,
             denied_total=2000, appealed=230,
             overturned_total=184,
             extended_approved=200,
             decision_time_avg_days=4.0,
             decision_time_median_days=3.0,
             members=50000,
             partial_denial_basis="denial",
             drugs_excluded=True),
         PostingRow(
             "invented_eta", "medicare_advantage",
             "2025", request_type="standard",
             requests=110000, approved=96250,
             denied_total=13750, appealed=805,
             overturned_total=644,
             extended_approved=2200,
             decision_time_avg_days=3.1,
             decision_time_median_days=2.0,
             members=450000,
             partial_denial_basis="denial",
             drugs_excluded=True,
             is_rollup=True)],
        synthetic=True))

    # Combined masks expedited: standard denies
    # 5%, expedited denies 40%, combined posts
    # 9,000 of 110,000 = 8.18%. Counts are
    # consistent; the presentation reviews.
    runs.append(OverturnLedgerRun(
        "combined_masks_expedited",
        [PostingRow(
            "invented_theta",
            "medicare_advantage", "2025",
            request_type="standard",
            requests=100000, approved=95000,
            denied_total=5000, appealed=575,
            overturned_total=460,
            extended_approved=2000,
            decision_time_avg_days=3.0,
            decision_time_median_days=2.0,
            members=500000,
            partial_denial_basis="denial",
            drugs_excluded=True),
         PostingRow(
             "invented_theta",
             "medicare_advantage", "2025",
             request_type="expedited",
             requests=10000, approved=6000,
             denied_total=4000, appealed=460,
             overturned_total=368,
             extended_approved=200,
             decision_time_avg_days=1.5,
             decision_time_median_days=1.0,
             members=500000,
             partial_denial_basis="denial",
             drugs_excluded=True),
         PostingRow(
             "invented_theta",
             "medicare_advantage", "2025",
             request_type="combined",
             requests=110000, approved=101000,
             denied_total=9000, appealed=1035,
             overturned_total=828,
             extended_approved=2200,
             decision_time_avg_days=2.9,
             decision_time_median_days=2.0,
             members=500000,
             partial_denial_basis="denial",
             drugs_excluded=True)],
        synthetic=True))

    # Cross-basis ranking refused: one Medicare
    # Advantage posting counting partials as
    # denials with drugs excluded, one Medicaid
    # posting counting partials as approvals
    # with drugs included. Each posting audits
    # on its own; ranking across them refuses.
    runs.append(OverturnLedgerRun(
        "cross_basis_ranking_refused",
        _split_rows("invented_iota")
        + _split_rows(
            "invented_kappa", program="medicaid",
            partial_denial_basis="approval",
            drugs_excluded=False),
        synthetic=True))

    # Small appeal denominator: 15 appeals in
    # total, so the overturn rate is unstable
    # even though the counts are consistent.
    rows = _split_rows("invented_lambda")
    rows[0].appealed = 12
    rows[0].overturned_full = 8
    rows[0].overturned_partial = 2
    rows[1].appealed = 3
    rows[1].overturned_full = 2
    rows[1].overturned_partial = 0
    runs.append(OverturnLedgerRun(
        "small_appeal_denominator", rows,
        synthetic=True))

    return runs
