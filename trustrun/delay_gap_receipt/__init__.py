"""Delay gap receipt.

Prior art, credited, not claimed.
The delay gap itself, liquidated damages
(LD) cover, and delay-in-start-up (DSU)
cover are established ground and are not
claimed here. STL Partners for Foresight
Works with Howden input, "When Days Cost
Millions: Getting Ahead of Data Center
Delay Risk" (December 8, 2026, n=99),
reported that 79% estimate contracts plus
insurance cover less than half of delay
exposure. Its illustrative 60MW, 120-day
delay put tenant compensation at $86M
against $6-12M of contractor LD
recoverable, a $74-80M gap, and noted DSU
generally requires insured physical
damage. Munich Re already offers LD cover
(The Insurer, November 24, 2026). None of
those reports, products, or numbers is
claimed here, and no anchor number enters
this receipt's math. The figures above are
benchmark anchors credited to their
sources, never findings of this module.

The unclaimed slice built here is the open,
deterministic cross-contract receipt over
supplied values only. One case supplies the
tenant compensation rate per day and cap,
the contractor LD rate per day and cap,
the DSU terms (whether the trigger
requires physical damage, the limit, and
the indemnity period in days if supplied),
and the delay days split by damage-caused
versus non-damage cause. The receipt
recomputes tenant compensation owed, LD
recoverable, DSU recoverable, the uncovered
gap in total and per day, and the coverage
share on a named denominator: total tenant
compensation owed.

Rate bases, stated once. Tenant
compensation owed is the tenant rate times
total delay days, capped at the tenant cap
when one is supplied. LD recoverable is
the LD rate times total delay days,
damage and non-damage alike, capped at
the LD cap when one is supplied; no
allocation of LD between damage and
non-damage days is invented. DSU
recoverable uses the tenant compensation
rate as its per-day basis, times the DSU
covered days, capped at the DSU limit
when one is supplied. Covered days are
the damage-caused days when the DSU
trigger requires physical damage, all
delay days when it does not, and in either
case no more than the indemnity period
when one is supplied. No waiting period,
deductible, or franchise is supplied, so
none is invented. A cap, limit, or
indemnity period left as None means none
was supplied, so that bound does not bind
in the recomputation.

Double counting is decided, not hidden.
Raw LD plus raw DSU can exceed tenant
compensation owed, because each contract
is recomputed on its own terms. The
receipt reports both raw components, the
raw total, and the excess over tenant
owed. For the coverage share and the
uncovered gap, total cover is capped at
tenant compensation owed, so the share
never exceeds 1 and the gap never goes
negative. The excess is flagged for
review, never netted away silently.

Headline checks block by name: a "delay
exposure covered" claim signed while the
uncovered gap is above zero, and a "DSU
covers the delay" claim signed while
non-damage days sit outside a
damage-triggered DSU. A claimed coverage
rate is checked against the recomputed
quantity its label promises, within half a
percentage point. Binding caps and limits,
an uncovered gap, non-damage days outside
the DSU trigger, and excess cover review
by name. Undefined quantities are None,
never zero and never guessed: the gap per
day with zero total delay days is None,
and every share on the tenant-owed
denominator is None when tenant owed is
zero.

Scope: a deterministic auditor over
supplied values. It judges the arithmetic
across the three contracts and the
headline, not whether any contract was
well bought, whether a cause was truly
damage-caused, or whether a claim would
be paid. The claim-matching tolerance is
an auditor bar set here, not a finding
from the credited work. The reference
scenarios are deterministic synthetic stub
cases with round numbers, labelled
synthetic. They are not measurements of
any project, contract, or policy.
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
# promise a covered exposure, so a generic
# headline that matches the coverage share
# while an uncovered gap sits open blocks.
CLAIM_LABELS = {
    "coverage_share": "coverage_share",
    "coverage_rate": "coverage_share",
    "delay_coverage_share": "coverage_share",
    "covered_share": "coverage_share",
    "uncovered_share": "uncovered_share",
    "uncovered_gap_share": "uncovered_share",
    "ld_recovery_share": "ld_recovery_share",
    "dsu_recovery_share": "dsu_recovery_share",
    "damage_day_share": "damage_day_share",
    "non_damage_day_share": "non_damage_day_share",
    "success": "coverage_share",
    "overall": "coverage_share",
    "headline": "coverage_share",}
_GENERIC_LABELS = ("success", "overall", "headline")

# Denominators, stated once so every rate in
# the receipt can be re-checked by hand.
RATE_DENOMINATORS = {
    "coverage_share":
        "total cover capped at tenant compensation "
        "owed / total tenant compensation owed; "
        "None when tenant owed is zero",
    "uncovered_share": "uncovered gap / total tenant "
        "compensation owed; None when tenant owed "
        "is zero",
    "raw_coverage_share": "raw LD recoverable plus "
        "raw DSU recoverable, before capping cover "
        "at tenant owed / total tenant compensation "
        "owed; None when tenant owed is zero; may "
        "exceed 1 when the contracts double-count",
    "ld_recovery_share": "contractor LD recoverable "
        "/ total tenant compensation owed; None "
        "when tenant owed is zero",
    "dsu_recovery_share": "DSU recoverable / total "
        "tenant compensation owed; None when "
        "tenant owed is zero",
    "damage_day_share": "damage-caused delay days / "
        "total delay days; None with zero total days",
    "non_damage_day_share": "non-damage delay days "
        "/ total delay days; None with zero total "
        "days",
    "uncovered_gap_per_day": "uncovered gap / total "
        "delay days; None with zero total days",}

PRIOR_ART_REGISTRY = (
    {"name": "STL Partners When Days Cost Millions",
        "source": "STL Partners for Foresight Works "
            "with Howden input",
        "date": "2026-12-08",
        "owns": ("data center delay-risk report "
            "(n=99): 79% estimate contracts plus "
            "insurance cover less than half of delay "
            "exposure; illustrative 60MW 120-day "
            "delay at $86M tenant compensation vs "
            "$6-12M contractor LD recoverable, a "
            "$74-80M gap; DSU generally requires "
            "insured physical damage"),
        "not_claimed": ("the report, the delay gap, "
            "and every number in it; no anchor "
            "figure enters this receipt's math"),},
    {"name": "Munich Re LD cover",
        "source": "The Insurer",
        "date": "2026-11-24",
        "owns": "liquidated damages cover product",
        "not_claimed": ("the product and LD or DSU "
            "cover itself; no figure from it enters "
            "this receipt"),},)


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


@dataclass
class DelayTermsRow(object):
    """The supplied cross-contract terms.

    Rates are per delay day, in one currency
    the caller keeps consistent; the receipt
    never converts. A cap, DSU limit, or
    indemnity period of None means none was
    supplied, so that bound does not bind.
    dsu_requires_physical_damage says whether
    the DSU trigger requires insured physical
    damage. Delay days are split by cause:
    damage_delay_days and
    non_damage_delay_days.
    """

    tenant_compensation_rate_per_day: object
    contractor_ld_rate_per_day: object
    project: object = "project"
    tenant_compensation_cap: object = None
    contractor_ld_cap: object = None
    dsu_requires_physical_damage: object = True
    dsu_limit: object = None
    dsu_indemnity_period_days: object = None
    damage_delay_days: object = 0
    non_damage_delay_days: object = 0

    def __post_init__(self):
        self.tenant_compensation_rate_per_day = \
            _check_non_negative(
                "tenant_compensation_rate_per_day",
                self.tenant_compensation_rate_per_day)
        self.contractor_ld_rate_per_day = \
            _check_non_negative(
                "contractor_ld_rate_per_day",
                self.contractor_ld_rate_per_day)
        self.project = _check_id("project", self.project)
        self.tenant_compensation_cap = \
            _check_optional_non_negative(
                "tenant_compensation_cap",
                self.tenant_compensation_cap)
        self.contractor_ld_cap = \
            _check_optional_non_negative(
                "contractor_ld_cap", self.contractor_ld_cap)
        self.dsu_requires_physical_damage = _check_bool(
            "dsu_requires_physical_damage",
            self.dsu_requires_physical_damage)
        self.dsu_limit = _check_optional_non_negative(
            "dsu_limit", self.dsu_limit)
        self.dsu_indemnity_period_days = \
            _check_optional_non_negative(
                "dsu_indemnity_period_days",
                self.dsu_indemnity_period_days)
        self.damage_delay_days = _check_non_negative(
            "damage_delay_days", self.damage_delay_days)
        self.non_damage_delay_days = _check_non_negative(
            "non_damage_delay_days", self.non_damage_delay_days)


# Short aliases accepted in supplied dicts,
# renamed to the canonical field. Supplying
# both an alias and its canonical field is
# an error, never a silent pick.
_TERMS_ALIASES = {
    "tenant_rate_per_day":
        "tenant_compensation_rate_per_day",
    "tenant_cap": "tenant_compensation_cap",
    "ld_rate_per_day": "contractor_ld_rate_per_day",
    "ld_cap": "contractor_ld_cap",
    "dsu_requires_damage":
        "dsu_requires_physical_damage",
    "damage_days": "damage_delay_days",
    "non_damage_days": "non_damage_delay_days",}
_SUMMARY_ALIASES = {
    "claimed_rate": "claimed_coverage_rate",
    "claims_covered": "claims_delay_exposure_covered",
    "claims_dsu_covers": "claims_dsu_covers_delay",}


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


def _as_terms(row):
    if isinstance(row, DelayTermsRow):
        return row
    if isinstance(row, dict):
        try:
            return DelayTermsRow(
                **_apply_aliases(row, _TERMS_ALIASES))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError(
        "terms must be a DelayTermsRow or dict")


@dataclass
class SummaryRow(object):
    """The run-level claims as presented.

    claims_delay_exposure_covered and
    claims_dsu_covers_delay are the headline
    claims. claimed_coverage_rate and
    claimed_label are a claimed headline
    number and what it promises.
    """

    project: str = "project"
    claims_delay_exposure_covered: object = False
    claims_dsu_covers_delay: object = False
    claimed_coverage_rate: object = None
    claimed_label: object = None

    def __post_init__(self):
        self.project = _check_id("project", self.project)
        self.claims_delay_exposure_covered = _check_bool(
            "claims_delay_exposure_covered",
            self.claims_delay_exposure_covered)
        self.claims_dsu_covers_delay = _check_bool(
            "claims_dsu_covers_delay",
            self.claims_dsu_covers_delay)
        self.claimed_coverage_rate = _check_optional_number(
            "claimed_coverage_rate",
            self.claimed_coverage_rate)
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
class DelayGapRun(object):
    """One supplied delay-gap case.

    terms is one DelayTermsRow (or dict).
    summary may be one SummaryRow, a list of
    them, or None when no headline was
    presented.
    """

    name: str = "delay_gap_run"
    terms: object = None
    summary: object = None
    synthetic: object = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        if self.terms is None:
            raise ValueError("terms must be supplied")
        self.terms = _as_terms(self.terms)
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


_TERMS_KEYS = (
    "tenant_compensation_rate_per_day",
    "contractor_ld_rate_per_day", "project",
    "tenant_compensation_cap", "contractor_ld_cap",
    "dsu_requires_physical_damage", "dsu_limit",
    "dsu_indemnity_period_days", "damage_delay_days",
    "non_damage_delay_days")
_SUMMARY_KEYS = (
    "claims_delay_exposure_covered",
    "claims_dsu_covers_delay", "claimed_coverage_rate",
    "claimed_label")


def _run_from_dict(row):
    row = dict(row)
    # Flat supplied values split into terms and
    # summary; nested terms/summary win by
    # being explicit, and mixing the two forms
    # for the same side is an error.
    flat_terms = {}
    for key in list(row):
        if key in _TERMS_KEYS or key in _TERMS_ALIASES:
            flat_terms[key] = row.pop(key)
    flat_summary = {}
    for key in list(row):
        if key in _SUMMARY_KEYS or key in _SUMMARY_ALIASES:
            flat_summary[key] = row.pop(key)
    if flat_terms:
        if "terms" in row:
            raise ValueError(
                "supply terms nested or flat, not both")
        row["terms"] = flat_terms
    if flat_summary:
        if "summary" in row:
            raise ValueError(
                "supply summary nested or flat, not both")
        row["summary"] = flat_summary
    try:
        return DelayGapRun(**row)
    except TypeError as error:
        raise ValueError(str(error))


def _as_run(run, name=None):
    if isinstance(run, DelayGapRun):
        result = run
    elif isinstance(run, DelayTermsRow):
        result = DelayGapRun(terms=run)
    elif isinstance(run, dict):
        result = _run_from_dict(run)
    elif isinstance(run, (list, tuple)):
        if len(run) == 1:
            result = DelayGapRun(terms=run[0])
        elif len(run) == 2:
            result = DelayGapRun(terms=run[0], summary=run[1])
        else:
            raise ValueError(
                "run list must be [terms] or [terms, summary]")
    else:
        raise ValueError(
            "run must be a DelayGapRun, DelayTermsRow, "
            "dict, or [terms, summary] list")
    if name is not None:
        result = DelayGapRun(name=name, terms=result.terms,
            summary=result.summary_rows,
            synthetic=result.synthetic)
    return result


def _ratio(numerator, denominator):
    if denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _capped(uncapped, cap):
    """(value, binding) for one optional cap."""
    if cap is None:
        return uncapped, False
    return min(uncapped, cap), uncapped > cap + BAR_EPSILON


def _case_stats(run):
    terms = run.terms
    damage_days = terms.damage_delay_days
    non_damage_days = terms.non_damage_delay_days
    total_days = damage_days + non_damage_days
    tenant_rate = terms.tenant_compensation_rate_per_day
    ld_rate = terms.contractor_ld_rate_per_day

    tenant_uncapped = tenant_rate * total_days
    tenant_owed, tenant_cap_binding = _capped(
        tenant_uncapped, terms.tenant_compensation_cap)
    ld_uncapped = ld_rate * total_days
    ld_recoverable, ld_cap_binding = _capped(
        ld_uncapped, terms.contractor_ld_cap)

    if terms.dsu_requires_physical_damage:
        dsu_eligible_days = damage_days
        excluded_by_trigger = non_damage_days
    else:
        dsu_eligible_days = total_days
        excluded_by_trigger = 0.0
    indemnity = terms.dsu_indemnity_period_days
    if indemnity is None:
        dsu_covered_days = dsu_eligible_days
        indemnity_binding = False
    else:
        dsu_covered_days = min(dsu_eligible_days, indemnity)
        indemnity_binding = (
            dsu_eligible_days > indemnity + BAR_EPSILON)
    # DSU rate basis: the tenant compensation
    # rate per covered day.
    dsu_uncapped = tenant_rate * dsu_covered_days
    dsu_recoverable, dsu_limit_binding = _capped(
        dsu_uncapped, terms.dsu_limit)

    raw_total = ld_recoverable + dsu_recoverable
    # Cover capped at tenant owed for the
    # share and the gap; the raw components
    # and the excess stay reported above it.
    capped_cover = min(raw_total, tenant_owed)
    excess = max(0.0, raw_total - tenant_owed)
    uncovered_gap = max(0.0, tenant_owed - raw_total)

    summary_row = run.summary
    return {
        "project": terms.project,
        "tenant_compensation_rate_per_day": tenant_rate,
        "tenant_compensation_cap":
            terms.tenant_compensation_cap,
        "contractor_ld_rate_per_day": ld_rate,
        "contractor_ld_cap": terms.contractor_ld_cap,
        "dsu_requires_physical_damage":
            terms.dsu_requires_physical_damage,
        "dsu_limit": terms.dsu_limit,
        "dsu_indemnity_period_days": indemnity,
        "damage_delay_days": damage_days,
        "non_damage_delay_days": non_damage_days,
        "total_delay_days": total_days,
        "damage_day_share": _ratio(damage_days, total_days),
        "non_damage_day_share": _ratio(
            non_damage_days, total_days),
        "tenant_compensation_owed_uncapped": tenant_uncapped,
        "tenant_compensation_owed": tenant_owed,
        "tenant_compensation_cap_binding": tenant_cap_binding,
        "contractor_ld_uncapped": ld_uncapped,
        "contractor_ld_recoverable": ld_recoverable,
        "ld_cap_binding": ld_cap_binding,
        "dsu_eligible_days": dsu_eligible_days,
        "dsu_covered_days": dsu_covered_days,
        "dsu_days_excluded_by_trigger": excluded_by_trigger,
        "dsu_days_excluded_by_indemnity_period":
            dsu_eligible_days - dsu_covered_days,
        "dsu_uncapped": dsu_uncapped,
        "dsu_recoverable": dsu_recoverable,
        "dsu_limit_binding": dsu_limit_binding,
        "dsu_indemnity_period_binding": indemnity_binding,
        "total_recoverable_raw": raw_total,
        "total_cover_capped_at_tenant_owed": capped_cover,
        "excess_cover_over_tenant_owed": excess,
        "uncovered_gap": uncovered_gap,
        "uncovered_gap_per_day": _ratio(
            uncovered_gap, total_days),
        "coverage_share": _ratio(capped_cover, tenant_owed),
        "uncovered_share": _ratio(uncovered_gap, tenant_owed),
        "raw_coverage_share": _ratio(raw_total, tenant_owed),
        "ld_recovery_share": _ratio(ld_recoverable, tenant_owed),
        "dsu_recovery_share": _ratio(
            dsu_recoverable, tenant_owed),
        "claims_delay_exposure_covered": bool(
            summary_row
            and summary_row.claims_delay_exposure_covered),
        "claims_dsu_covers_delay": bool(
            summary_row and summary_row.claims_dsu_covers_delay),
        "claimed_coverage_rate": (
            summary_row.claimed_coverage_rate
            if summary_row else None),
        "claimed_label": (summary_row.claimed_label
            if summary_row else None),
        "summary_count": len(run.summary_rows),
        "cover_basis": {
            "tenant_compensation_owed":
                "tenant rate x total delay days, "
                "capped at the tenant cap if supplied",
            "contractor_ld_recoverable":
                "LD rate x total delay days, capped "
                "at the LD cap if supplied; not "
                "allocated between damage and "
                "non-damage days",
            "dsu_recoverable":
                "tenant compensation rate x DSU "
                "covered days, capped at the DSU "
                "limit if supplied; covered days are "
                "damage-caused days when the trigger "
                "requires physical damage, else all "
                "delay days, and no more than the "
                "indemnity period if supplied",
            "total_cover_capped_at_tenant_owed":
                "raw LD plus raw DSU, capped at "
                "tenant compensation owed for the "
                "coverage share and uncovered gap; "
                "the excess is reported, not hidden",
        },
    }


def _matches(claimed, value):
    return (value is not None
        and abs(claimed - value) <= MAX_CLAIM_GAP + BAR_EPSILON)


def _fmt(value):
    if value is None:
        return "undeclared"
    return "%.4f" % value if isinstance(value, float) else str(value)


def _money(value):
    return "%.2f" % value


def _days(value):
    return "%g" % value


def _structural_findings(stats):
    """Reviews for the recomputed structure.

    A binding cap, an uncovered gap, or excess
    cover is a fact to flag, not a misstatement
    by itself; it blocks only through a
    headline claim that denies it.
    """
    reviews = []
    if stats["uncovered_gap"] > BAR_EPSILON:
        reviews.append("uncovered_gap: uncovered gap %s "
            "over %s total delay day(s), %s per day, "
            "coverage share %s on tenant compensation "
            "owed %s" % (_money(stats["uncovered_gap"]),
               _days(stats["total_delay_days"]),
               _money(stats["uncovered_gap_per_day"])
               if stats["uncovered_gap_per_day"] is not None
               else "undeclared",
               _fmt(stats["coverage_share"]),
               _money(stats["tenant_compensation_owed"])))
    if stats["tenant_compensation_cap_binding"]:
        reviews.append(
            "tenant_compensation_cap_binding: tenant "
            "compensation uncapped %s exceeds the "
            "supplied cap %s, so tenant owed is the "
            "cap" % (_money(
                   stats["tenant_compensation_owed_uncapped"]),
               _money(stats["tenant_compensation_cap"])))
    if stats["ld_cap_binding"]:
        reviews.append("ld_cap_binding: contractor LD "
            "uncapped %s exceeds the supplied LD cap "
            "%s, so LD recoverable is the cap"
            % (_money(stats["contractor_ld_uncapped"]),
               _money(stats["contractor_ld_cap"])))
    if stats["dsu_limit_binding"]:
        reviews.append("dsu_limit_binding: DSU "
            "uncapped %s exceeds the supplied DSU "
            "limit %s, so DSU recoverable is the limit"
            % (_money(stats["dsu_uncapped"]),
               _money(stats["dsu_limit"])))
    if stats["dsu_indemnity_period_binding"]:
        reviews.append("dsu_indemnity_period_binding: "
            "DSU eligible days %s exceed the supplied "
            "indemnity period %s day(s), so %s day(s) "
            "sit outside the indemnity period"
            % (_days(stats["dsu_eligible_days"]),
               _days(stats["dsu_indemnity_period_days"]),
               _days(stats[
                   "dsu_days_excluded_by_indemnity_period"])))
    if (stats["dsu_requires_physical_damage"]
            and stats["non_damage_delay_days"] > BAR_EPSILON):
        reviews.append(
            "non_damage_days_outside_dsu_trigger: %s "
            "non-damage delay day(s) carry no DSU "
            "cover because the DSU trigger requires "
            "physical damage"
            % _days(stats["non_damage_delay_days"]))
    if stats["excess_cover_over_tenant_owed"] > BAR_EPSILON:
        reviews.append("excess_cover_over_tenant_owed: "
            "raw LD %s plus raw DSU %s exceeds tenant "
            "compensation owed %s by %s; total cover "
            "is capped at tenant owed for the coverage "
            "share and the gap"
            % (_money(stats["contractor_ld_recoverable"]),
               _money(stats["dsu_recoverable"]),
               _money(stats["tenant_compensation_owed"]),
               _money(stats["excess_cover_over_tenant_owed"])))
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
    if stats["claims_delay_exposure_covered"]:
        if stats["uncovered_gap"] > BAR_EPSILON:
            blocks.append(
                "delay_exposure_covered_claim_over_"
                "uncovered_gap: headline claims delay "
                "exposure covered while the uncovered "
                "gap is %s on tenant compensation owed "
                "%s, coverage share %s"
                % (_money(stats["uncovered_gap"]),
                   _money(stats["tenant_compensation_owed"]),
                   _fmt(stats["coverage_share"])))
    if stats["claims_dsu_covers_delay"]:
        if (stats["dsu_requires_physical_damage"]
                and stats["non_damage_delay_days"]
                > BAR_EPSILON):
            blocks.append(
                "dsu_covers_delay_claim_over_non_damage_"
                "days: headline claims DSU covers the "
                "delay while %s non-damage delay day(s) "
                "carry no DSU cover because the DSU "
                "trigger requires physical damage"
                % _days(stats["non_damage_delay_days"]))
    if stats["claimed_coverage_rate"] is not None:
        _rate_claim_findings(stats, blocks, reviews)


def _rate_claim_findings(stats, blocks, reviews):
    claimed = stats["claimed_coverage_rate"]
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
            and stats["uncovered_gap"] > BAR_EPSILON):
        blocks.append("generic_headline_over_uncovered_gap: "
            "generic headline %.4f labelled %r matches "
            "coverage share %.4f while the uncovered "
            "gap is %s" % (claimed, label, measured,
               _money(stats["uncovered_gap"])))
        return
    if measured is None:
        blocks.append("headline_without_measurement: "
            "headline %.4f labelled %r promises %s, "
            "which the supplied values do not measure"
            % (claimed, label, promised))
        return
    if abs(claimed - measured) > MAX_CLAIM_GAP + BAR_EPSILON:
        blocks.append("headline_mismatch: headline %.4f "
            "labelled %r does not match recomputed %s "
            "%.4f" % (claimed, label, promised, measured))


@dataclass
class DelayGapReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK over
    the whole case. blocks and reviews are
    named findings with the amounts and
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


def audit_delay_gap(run, name=None):
    """Audit one supplied delay-gap case.

    Accepts a DelayGapRun, a DelayTermsRow, a
    run dict (nested or flat), or a
    [terms, summary] list. Verdict is BLOCK
    when any finding blocks, else REVIEW when
    any finding reviews, else READY.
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
    return DelayGapReceipt(name=run.name, verdict=verdict,
        synthetic=run.synthetic, stats=stats,
        blocks=blocks, reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_delay_gap


def cover_breakdown(run):
    """Per-contract recomputed cover quantities."""
    stats = audit_delay_gap(run).stats
    keys = ("total_delay_days", "damage_delay_days",
        "non_damage_delay_days",
        "tenant_compensation_owed",
        "tenant_compensation_cap_binding",
        "contractor_ld_recoverable", "ld_cap_binding",
        "dsu_eligible_days", "dsu_covered_days",
        "dsu_recoverable", "dsu_limit_binding",
        "dsu_indemnity_period_binding",
        "total_recoverable_raw",
        "total_cover_capped_at_tenant_owed",
        "excess_cover_over_tenant_owed",
        "uncovered_gap", "uncovered_gap_per_day",
        "coverage_share", "uncovered_share")
    return dict((key, stats[key]) for key in keys)


def summary(receipt):
    """One-line plain summary of the case."""
    stats = receipt.stats
    lines = ["%s: %s (synthetic=%s)" % (
        receipt.name, receipt.verdict, receipt.synthetic)]
    lines.append("days %s damage %s non-damage %s "
        "tenant-owed %s ld %s dsu %s gap %s "
        "gap-per-day %s coverage %s" % (
            _days(stats["total_delay_days"]),
            _days(stats["damage_delay_days"]),
            _days(stats["non_damage_delay_days"]),
            _money(stats["tenant_compensation_owed"]),
            _money(stats["contractor_ld_recoverable"]),
            _money(stats["dsu_recoverable"]),
            _money(stats["uncovered_gap"]),
            _money(stats["uncovered_gap_per_day"])
            if stats["uncovered_gap_per_day"] is not None
            else "undeclared",
            _fmt(stats["coverage_share"])))
    return "\n".join(lines)


def _terms(**kwargs):
    """Deterministic synthetic supplied terms."""
    defaults = {"project": "project_a",
        "tenant_compensation_rate_per_day": 100,
        "tenant_compensation_cap": 2000,
        "contractor_ld_rate_per_day": 0,
        "contractor_ld_cap": 2000,
        "dsu_requires_physical_damage": True,
        "dsu_limit": 2000,
        "dsu_indemnity_period_days": 30,
        "damage_delay_days": 10,
        "non_damage_delay_days": 0}
    defaults.update(kwargs)
    return DelayTermsRow(**defaults)


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, terms, claims=None):
    return DelayGapRun(name=name, terms=terms,
        summary=_claims() if claims is None else claims,
        synthetic=True)


def reference_scenarios():
    """Synthetic reference scenarios.

    Each entry is one supplied case with
    round numbers. Tests pin the verdict and
    headline numbers of every scenario.
    Labelled synthetic; not measurements of
    any project, contract, or policy.
    """
    gap_terms = _terms(contractor_ld_rate_per_day=30,
        damage_delay_days=0, non_damage_delay_days=10)
    return [
        _scenario("clean_fully_covered_ready", _terms(),
            claims=_claims(
                claims_delay_exposure_covered=True,
                claims_dsu_covers_delay=True,
                claimed_coverage_rate=1.0,
                claimed_label="coverage_share")),
        _scenario("uncovered_gap_review", gap_terms),
        _scenario("delay_exposure_covered_claim_blocks",
            _terms(contractor_ld_rate_per_day=30,
                damage_delay_days=0,
                non_damage_delay_days=10),
            claims=_claims(
                claims_delay_exposure_covered=True)),
        _scenario("dsu_covers_delay_claim_over_non_damage",
            _terms(damage_delay_days=5,
                non_damage_delay_days=5),
            claims=_claims(claims_dsu_covers_delay=True)),
        _scenario("ld_cap_binding_review",
            _terms(contractor_ld_rate_per_day=80,
                contractor_ld_cap=300,
                damage_delay_days=0,
                non_damage_delay_days=10)),
        _scenario("dsu_limit_binding_review",
            _terms(dsu_limit=400)),
        _scenario("dsu_indemnity_period_binding_review",
            _terms(tenant_compensation_cap=10000,
                dsu_limit=10000,
                dsu_indemnity_period_days=10,
                damage_delay_days=20)),
        _scenario("dsu_without_damage_trigger_ready",
            _terms(dsu_requires_physical_damage=False,
                damage_delay_days=2,
                non_damage_delay_days=8),
            claims=_claims(
                claims_delay_exposure_covered=True,
                claims_dsu_covers_delay=True,
                claimed_coverage_rate=1.0,
                claimed_label="coverage_share")),
        _scenario("tenant_cap_binding_excess_review",
            _terms(tenant_compensation_cap=600)),
        _scenario("claimed_coverage_rate_mismatch_blocks",
            _terms(contractor_ld_rate_per_day=30,
                damage_delay_days=0,
                non_damage_delay_days=10),
            claims=_claims(claimed_coverage_rate=0.9,
                claimed_label="coverage_share")),
        _scenario("claimed_coverage_within_tolerance_ready",
            _terms(),
            claims=_claims(
                claims_delay_exposure_covered=True,
                claims_dsu_covers_delay=True,
                claimed_coverage_rate=0.996,
                claimed_label="coverage_share")),
        _scenario("zero_delay_days_ready",
            _terms(damage_delay_days=0,
                non_damage_delay_days=0),
            claims=_claims(
                claims_delay_exposure_covered=True,
                claims_dsu_covers_delay=True)),
        _scenario("zero_tenant_owed_review",
            _terms(tenant_compensation_rate_per_day=0,
                contractor_ld_rate_per_day=10,
                damage_delay_days=5,
                non_damage_delay_days=5)),
        _scenario("generic_headline_over_uncovered_gap",
            _terms(contractor_ld_rate_per_day=30,
                damage_delay_days=0,
                non_damage_delay_days=10),
            claims=_claims(claimed_coverage_rate=0.3,
                claimed_label="overall")),
        _scenario("headline_without_measurement_blocks",
            _terms(damage_delay_days=0,
                non_damage_delay_days=0),
            claims=_claims(claimed_coverage_rate=1.0,
                claimed_label="coverage_share")),
        _scenario("excess_cover_double_count_review",
            _terms(contractor_ld_rate_per_day=50)),
        _scenario("non_damage_covered_by_ld_review",
            _terms(contractor_ld_rate_per_day=100,
                damage_delay_days=0,
                non_damage_delay_days=10)),
    ]


# Family-style alias.
reference_runs = reference_scenarios


def labeled_rows(date="2026-12-31"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying
    the verdict and the recomputed quantities
    the receipt computed. Synthetic
    throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_delay_gap(run)
        stats = receipt.stats
        rows.append({"module": "delay_gap_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "project": stats["project"],
            "total_delay_days": stats["total_delay_days"],
            "damage_delay_days": stats["damage_delay_days"],
            "non_damage_delay_days":
                stats["non_damage_delay_days"],
            "tenant_compensation_owed":
                stats["tenant_compensation_owed"],
            "tenant_compensation_cap_binding":
                stats["tenant_compensation_cap_binding"],
            "contractor_ld_recoverable":
                stats["contractor_ld_recoverable"],
            "ld_cap_binding": stats["ld_cap_binding"],
            "dsu_eligible_days": stats["dsu_eligible_days"],
            "dsu_covered_days": stats["dsu_covered_days"],
            "dsu_recoverable": stats["dsu_recoverable"],
            "dsu_limit_binding": stats["dsu_limit_binding"],
            "dsu_indemnity_period_binding":
                stats["dsu_indemnity_period_binding"],
            "total_recoverable_raw":
                stats["total_recoverable_raw"],
            "total_cover_capped_at_tenant_owed":
                stats["total_cover_capped_at_tenant_owed"],
            "excess_cover_over_tenant_owed":
                stats["excess_cover_over_tenant_owed"],
            "uncovered_gap": stats["uncovered_gap"],
            "uncovered_gap_per_day":
                stats["uncovered_gap_per_day"],
            "coverage_share": stats["coverage_share"],
            "uncovered_share": stats["uncovered_share"],
            "blocks": receipt.blocks, "reviews": receipt.reviews,
            "date": date,})
    return rows


__all__ = ["DelayTermsRow", "SummaryRow",
    "DelayGapRun", "DelayGapReceipt",
    "audit_delay_gap", "audit_run",
    "cover_breakdown", "summary",
    "reference_scenarios", "reference_runs",
    "labeled_rows", "RATE_DENOMINATORS",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS",
    "MAX_CLAIM_GAP",]
