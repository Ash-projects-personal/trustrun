"""Surcharge receipt.

Prior art, credited, not claimed. A Ship4wd
survey (October 2026, Pollfish, n=500 US SMB
owners and decision-makers shipping or
sourcing internationally; PR Newswire
2026-12-08, FreightWaves 2026-12-09) reports
that 77.4 percent of respondents were charged
shipping fees or surcharges they did not
expect when quoted or booked (18.0 percent
frequently, 51.6 percent occasionally, 7.8
percent once, 14.0 percent never, 8.6 percent
not sure), that only 12 percent had full
shipment visibility while 60.8 percent had
limited visibility or worse, that 93 percent
were negatively affected by disruptions, and
that 64.8 percent cite high shipping costs
as their primary 2027 concern. Those figures
are Ship4wd's survey results, not claimed and
not this module's data. Caveats on that
survey, stated because they bound what it
can sign: it is vendor-commissioned, reports
no margin of error, no fee-type list, no
reference period for the charges, and no
industry or revenue breakdown. It motivates
the question; it answers nothing here.

Surcharge tooling already exists and is not
claimed. Shipium prices surcharges before
label purchase inside rating and offers an
Always-On Audit that validates contract,
label, and invoice for enterprise and 3PL
shippers. Enveyo offers rate shopping, cost
modeling, and parcel and freight audit.
RateRunners, ShipHawk, nShift, and Reveel
reconcile billed charges after shipment
against contract or quote. Novelty here is
partial, and stated as such.

The unclaimed slice built here is an
independent auditor receipt over supplied
quote-versus-billed shipment history. It
scrapes nothing, runs no rating engine,
holds no carrier contract, and books
nothing. Rows are supplied by the operator.
The receipt recomputes unexpected-surcharge
incidence and magnitude on explicit
denominators and refuses to let one
denominator wear another's label: the share
of shipments hit, unexpected money as a
share of quoted spend, unexpected money as
a share of final billed spend, and the mean
per-shipment unexpected percentage of quote
are four different numbers answering four
different questions, and a headline carrying
one of them under another's label blocks by
name as denominator conflation. It audits
quote completeness class by class (named in
quote, excluded, or unknown) and refuses a
complete-quote claim while unknown classes
exist. It issues a calibrated pre-booking
risk interval for a supplied next quote only
from supplied comparable history with stated
provenance, and refuses prediction, by name
and with the interval left None, when the
history is too small, the basis mismatches
on lane, carrier, mode, currency, or unit,
or provenance is missing. It names masking:
a pooled incidence that hides a lane or
carrier running far hotter, a small-n Wilson
interval too wide to sign a headline, and
selection bias, because history drawn only
from disputed or audited shipments cannot
sign a fleet-wide claim.

Definitions, stated plainly. Each row is one
shipment with a quote total, a billed total,
the surcharge classes named in the quote
(with quoted amounts where the quote carried
them), the billed surcharge line items, lane,
carrier, mode, currency, dates, and the
provenance of the history the row came from.
Unexpected surcharge money for one shipment
is defined exactly: the full billed amount
of every billed surcharge class that was not
named in the quote, plus, for classes named
in the quote with a quoted amount, the
positive overage of billed over quoted on
that class. A named class billed at or under
its quoted amount contributes zero. A named
class whose quoted amount is unknown
contributes zero to the measured unexpected
amount and marks the measurement a lower
bound, because its overage cannot be
computed; that is reported, never guessed.
Base-rate movement between quote and bill is
not unexpected surcharge money; it shows up
in quote-to-final uplift, defined as
(billed_total - quote_total) / quote_total,
which is a different quantity and is never
substituted for the unexpected amount.
Incidence is shipments with unexpected money
above a half-cent divided by shipments with
a computable unexpected amount. Magnitude
is reported as mean, median, and p90 of
unexpected money as a percentage of quote,
over all shipments and over hit shipments
separately, because the two distributions
answer different questions. Pooled rates are
count-weighted or spend-weighted sums, never
an average of per-lane or per-carrier
percentages; a supplied rollup that matches
the average of percentages instead of the
weighted pool blocks by name. Undefined
quantities are None, never zero and never
guessed: a percentage-only row (a posted
rate with no totals) cannot be recomputed or
pooled, and a headline resting only on such
rows cannot be signed.

Scope: a deterministic audit over supplied
rows. It fetches nothing and judges the
arithmetic, the denominators, the
completeness claim, and the calibration, not
whether a carrier's surcharges are fair; a
high but accurately reported incidence is
not a block, while a low headline built on
the wrong denominator is. Thresholds are
auditor bars set here, not findings from the
credited work. The reference runs are
deterministic synthetic rows for invented
carriers and lanes, labelled synthetic, with
incidence magnitudes mirroring the Ship4wd
survey context above so the receipt logic
can be tested. They are not measurements of
any carrier, lane, or shipper, and the
survey is never presented as this module's
own data.
"""

import math
from dataclasses import dataclass, field

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited work. Rates are fractions
# between 0 and 1 unless named pct.
# A claimed rate may differ from the measured
# one by rounding, not substance: half a
# percentage point.
MAX_CLAIM_GAP = 0.005
# Unexpected money above half a cent counts
# as a hit; at or below it is rounding dust.
HIT_EPSILON = 0.005
# Totals must reconcile to base plus line
# items within a cent or a tenth of a percent
# of the total, whichever is larger.
TOTAL_TOLERANCE_ABS = 0.01
TOTAL_TOLERANCE_REL = 0.001
# Incidence over fewer shipments than this is
# unstable: at n=30 a rate near one half
# carries a Wilson half-width near eighteen
# points, so a headline on fewer cannot sign
# clean.
MIN_SHIPMENTS_FOR_STABLE_INCIDENCE = 30
# A calibrated interval needs at least this
# many comparable history shipments before
# its quantiles mean anything.
MIN_HISTORY_FOR_PREDICTION = 30
# Default interval coverage: the central 80
# percent of realized uplift in comparable
# history, q10 to q90.
DEFAULT_INTERVAL_COVERAGE = 0.80
# A predictability claim ("within X percent")
# with no coverage supplied is read as a 90
# percent coverage claim.
DEFAULT_PREDICTABLE_COVERAGE = 0.90
# Realized coverage may fall short of a
# claimed coverage by this much before the
# claim blocks rather than reviews.
MAX_COVERAGE_SHORTFALL = 0.02
# Masking: a lane or carrier group with at
# least this many shipments whose incidence
# clears the pooled incidence by this gap and
# at least this ratio is being hidden by the
# pool.
MASKING_MIN_GROUP = 10
MASKING_GAP = 0.25
MASKING_RATIO = 2.0
# Masking blocks, rather than reviews, when a
# headline or fleet-wide claim is being signed
# over a large group this much hotter than
# the pool.
MASKING_BLOCK_MIN_GROUP = 30
MASKING_BLOCK_GAP = 0.40
# Wilson interval z for a 95 percent band.
WILSON_Z = 1.96
# A Wilson half-width wider than this cannot
# sign a headline rate clean.
MAX_WILSON_HALF_WIDTH = 0.15

MODES = ("ocean", "air", "parcel", "ltl",
         "ftl", "rail", "intermodal", "courier")
PROVENANCE_SOURCES = ("all_shipments",
                      "disputed_only",
                      "audited_only",
                      "sampled")
# Provenance that cannot sign a fleet-wide
# claim or a prediction: rows selected
# because something already went wrong, or
# because someone chose to audit them.
SELECTED_SOURCES = ("disputed_only",
                    "audited_only")
UNIT_BASES = ("per_shipment", "per_kg",
              "per_lb", "per_cbm", "per_pallet",
              "per_container")

# Surcharge classes the receipt recognizes by
# name. A billed class outside this registry
# (and outside a run-supplied extension) is
# reported as an unrecognized class: the
# receipt will not silently bucket money it
# cannot name.
KNOWN_SURCHARGE_CLASSES = (
    "fuel", "bunker", "peak_season",
    "residential_delivery", "liftgate",
    "detention", "demurrage", "storage",
    "chassis", "congestion", "customs_exam",
    "customs_brokerage", "documentation",
    "security", "remote_area", "oversize",
    "overweight", "address_correction",
    "redelivery", "appointment",
    "insurance", "currency_adjustment",
    "war_risk", "piracy", "canal_transit",
    "port", "terminal_handling", "drayage",
    "hazmat", "temperature_control",
    "signature", "saturday_delivery",
    "dimensional_weight", "minimum_charge",
    "accessorial_other",
)

# Every recomputed headline quantity and the
# denominator it is computed on, named so a
# reader can re-derive each number.
RATE_DENOMINATORS = {
    "surcharge_incidence":
        "shipments hit / shipments measured",
    "unexpected_share_of_quote_spend":
        "unexpected money / quoted spend",
    "unexpected_share_of_final_spend":
        "unexpected money / billed spend",
    "mean_unexpected_pct_of_quote":
        "mean over shipments of unexpected / "
        "that shipment's quote",
    "median_unexpected_pct_of_quote":
        "median over shipments of unexpected "
        "/ that shipment's quote",
    "p90_unexpected_pct_of_quote":
        "p90 over shipments of unexpected / "
        "that shipment's quote",
    "mean_unexpected_pct_of_quote_hit":
        "mean over hit shipments only of "
        "unexpected / that shipment's quote",
    "pooled_uplift":
        "(billed spend - quoted spend) / "
        "quoted spend",
    "mean_uplift":
        "mean over shipments of (billed - "
        "quote) / that shipment's quote",
    "median_uplift":
        "median over shipments of (billed - "
        "quote) / that shipment's quote",
    "p90_uplift":
        "p90 over shipments of (billed - "
        "quote) / that shipment's quote",
    "quote_completeness_coverage":
        "classes named in quote / classes "
        "named, excluded, or unknown",
}

HEADLINE_LABELS = tuple(RATE_DENOMINATORS)

CLAIM_KEYS = (
    "headline", "headline_label",
    "surcharge_risk_rate",
    "pooled_incidence",
    "complete_quote", "fleet_wide",
    "predictable_within_pct",
    "predictable_coverage",
    "max_unexpected_pct_of_quote",
)

PRIOR_ART_REGISTRY = (
    {
        "name": "Ship4wd SMB shipping survey",
        "date": "2026-10 (PR Newswire "
                "2026-12-08; FreightWaves "
                "2026-12-09)",
        "finding": "77.4 percent of 500 US SMB "
                   "respondents charged fees or "
                   "surcharges they did not "
                   "expect when quoted or "
                   "booked; 12 percent full "
                   "visibility; 60.8 percent "
                   "limited visibility or worse",
        "caveats": "vendor-commissioned; no "
                   "margin of error, fee-type "
                   "list, reference period, or "
                   "industry/revenue breakdown",
        "claimed_here": False,
    },
    {
        "name": "Shipium",
        "date": "pre-2026 product",
        "finding": "pre-label surcharge pricing "
                   "inside rating; Always-On "
                   "Audit contract, label, and "
                   "invoice validation for "
                   "enterprise and 3PL shippers",
        "caveats": "rating and contract "
                   "validation, not an "
                   "independent receipt over "
                   "supplied history",
        "claimed_here": False,
    },
    {
        "name": "Enveyo",
        "date": "pre-2026 product",
        "finding": "rate shopping, cost "
                   "modeling, parcel and freight "
                   "audit",
        "caveats": "shipper tooling, not a "
                   "denominator-audited receipt",
        "claimed_here": False,
    },
    {
        "name": "RateRunners / ShipHawk / "
                "nShift / Reveel",
        "date": "pre-2026 products",
        "finding": "post-shipment "
                   "reconciliation of billed "
                   "charges against contract or "
                   "quote",
        "caveats": "reconciliation tooling; no "
                   "calibrated pre-booking "
                   "interval with provenance "
                   "gates over supplied history",
        "claimed_here": False,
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


def _check_optional_number(label, value):
    if value is None:
        return None
    return _check_number(label, value)


def _check_rate(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0.0 or value > 1.0:
        raise ValueError(
            "%s must be between 0 and 1" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _normalize_class(label, value):
    value = _check_id(label, value)
    return (value.strip().lower()
            .replace(" ", "_").replace("-", "_"))


def _check_date(label, value):
    # Dates are ISO calendar dates. Ordering is
    # an audit finding, not a construction
    # error, so only the shape is checked here.
    if value is None:
        return None
    value = _check_id(label, value)
    parts = value.split("-")
    ok = (len(parts) == 3 and len(parts[0]) == 4
          and len(parts[1]) == 2
          and len(parts[2]) == 2
          and all(p.isdigit() for p in parts))
    if not ok:
        raise ValueError(
            "%s must be an ISO date YYYY-MM-DD"
            % label)
    month = int(parts[1])
    day = int(parts[2])
    if not (1 <= month <= 12 and 1 <= day <= 31):
        raise ValueError(
            "%s is not a calendar date" % label)
    return value


def _check_currency(label, value):
    value = _check_id(label, value)
    value = value.strip().upper()
    if len(value) != 3 or not value.isalpha():
        raise ValueError(
            "%s must be a 3-letter currency code"
            % label)
    return value


@dataclass
class SurchargeLineItem(object):
    """One billed surcharge line item.

    amount may be negative only as data the
    audit then blocks on; a negative billed
    surcharge is a credit wearing a surcharge
    label, and the receipt names it instead of
    letting construction hide it.
    """

    surcharge_class: str
    amount: float

    def __post_init__(self):
        self.surcharge_class = _normalize_class(
            "surcharge_class", self.surcharge_class)
        self.amount = _check_number(
            "line item %s amount"
            % self.surcharge_class, self.amount)

    def to_dict(self):
        return {
            "surcharge_class": self.surcharge_class,
            "amount": self.amount,
        }


@dataclass
class QuotedSurcharge(object):
    """One surcharge class named in a quote.

    amount is the quoted amount where the
    quote carried one, or None where the class
    was named without an amount. A named class
    with no quoted amount cannot produce a
    measured overage, so the unexpected amount
    becomes a lower bound; see the module
    definitions.
    """

    surcharge_class: str
    amount: object = None

    def __post_init__(self):
        self.surcharge_class = _normalize_class(
            "surcharge_class", self.surcharge_class)
        self.amount = _check_optional_number(
            "quoted %s amount"
            % self.surcharge_class, self.amount)

    def to_dict(self):
        return {
            "surcharge_class": self.surcharge_class,
            "amount": self.amount,
        }


def _as_line_item(item):
    if isinstance(item, SurchargeLineItem):
        return item
    if isinstance(item, dict):
        unknown = sorted(set(item) - {
            "surcharge_class", "amount"})
        if unknown:
            raise ValueError(
                "unknown line item fields: %s"
                % ", ".join(unknown))
        return SurchargeLineItem(**item)
    if isinstance(item, (list, tuple)) and (
            len(item) == 2):
        return SurchargeLineItem(item[0], item[1])
    raise ValueError(
        "line item must be a SurchargeLineItem, "
        "dict, or (class, amount) pair")


def _as_quoted(item):
    if isinstance(item, QuotedSurcharge):
        return item
    if isinstance(item, str):
        return QuotedSurcharge(item, None)
    if isinstance(item, dict):
        unknown = sorted(set(item) - {
            "surcharge_class", "amount"})
        if unknown:
            raise ValueError(
                "unknown quoted surcharge fields: %s"
                % ", ".join(unknown))
        return QuotedSurcharge(**item)
    if isinstance(item, (list, tuple)) and (
            len(item) == 2):
        return QuotedSurcharge(item[0], item[1])
    raise ValueError(
        "quoted surcharge must be a "
        "QuotedSurcharge, class name, dict, or "
        "(class, amount) pair")


def _as_class_list(label, values):
    if values is None:
        return None
    out = []
    for value in values:
        name = _normalize_class(label, value)
        if name not in out:
            out.append(name)
    return tuple(out)


@dataclass
class ShipmentRow(object):
    """One supplied quote-versus-billed shipment.

    quote_total and billed_total are None only
    on a percentage-only row, which carries a
    posted rate instead and can be neither
    recomputed nor pooled. base_quote and
    base_billed, where supplied, let the
    receipt reconcile totals against base plus
    line items. excluded_classes are classes
    the quote explicitly excluded;
    unknown_classes are classes whose quote
    treatment is unknown, or None where quote
    completeness itself is unknown. source is
    the provenance of the history this row was
    drawn from. Negative amounts are accepted
    as data and blocked by the audit, so the
    finding is named in the receipt rather
    than hidden by a constructor error.
    """

    shipment_id: str
    lane: str
    carrier: str
    mode: str
    currency: str = "USD"
    quote_total: object = None
    billed_total: object = None
    base_quote: object = None
    base_billed: object = None
    quoted_surcharges: tuple = ()
    billed_surcharges: tuple = ()
    excluded_classes: tuple = ()
    unknown_classes: object = ()
    quote_date: object = None
    ship_date: object = None
    billed_date: object = None
    source: object = None
    unit_basis: str = "per_shipment"
    posted_unexpected_rate: object = None
    posted_incidence: object = None

    def __post_init__(self):
        self.shipment_id = _check_id(
            "shipment_id", self.shipment_id)
        self.lane = _check_id("lane", self.lane)
        self.carrier = _check_id(
            "carrier", self.carrier)
        if self.mode not in MODES:
            raise ValueError(
                "mode must be one of %s"
                % ", ".join(MODES))
        self.currency = _check_currency(
            "currency", self.currency)
        label = "shipment %s" % self.shipment_id
        for name in ("quote_total", "billed_total",
                     "base_quote", "base_billed"):
            setattr(self, name, _check_optional_number(
                label + " " + name,
                getattr(self, name)))
        self.quoted_surcharges = tuple(
            _as_quoted(q)
            for q in (self.quoted_surcharges or ()))
        self.billed_surcharges = tuple(
            _as_line_item(b)
            for b in (self.billed_surcharges or ()))
        quoted_names = [q.surcharge_class
                        for q in self.quoted_surcharges]
        if len(set(quoted_names)) != len(quoted_names):
            raise ValueError(
                "%s names a quoted surcharge class "
                "twice" % label)
        billed_names = [b.surcharge_class
                        for b in self.billed_surcharges]
        if len(set(billed_names)) != len(billed_names):
            raise ValueError(
                "%s bills a surcharge class twice; "
                "combine the line items" % label)
        self.excluded_classes = _as_class_list(
            label + " excluded_classes",
            self.excluded_classes) or ()
        self.unknown_classes = _as_class_list(
            label + " unknown_classes",
            self.unknown_classes)
        overlap = (set(quoted_names)
                   & set(self.excluded_classes))
        if overlap:
            raise ValueError(
                "%s both names and excludes %s"
                % (label, ", ".join(sorted(overlap))))
        if self.unknown_classes is not None:
            overlap = (
                (set(quoted_names)
                 | set(self.excluded_classes))
                & set(self.unknown_classes))
            if overlap:
                raise ValueError(
                    "%s marks %s unknown and also "
                    "named or excluded"
                    % (label,
                       ", ".join(sorted(overlap))))
        for name in ("quote_date", "ship_date",
                     "billed_date"):
            setattr(self, name, _check_date(
                label + " " + name,
                getattr(self, name)))
        if self.source is not None and (
                self.source not in PROVENANCE_SOURCES):
            raise ValueError(
                "source must be one of %s or None"
                % ", ".join(PROVENANCE_SOURCES))
        if self.unit_basis not in UNIT_BASES:
            raise ValueError(
                "unit_basis must be one of %s"
                % ", ".join(UNIT_BASES))
        self.posted_unexpected_rate = _check_rate(
            label + " posted_unexpected_rate",
            self.posted_unexpected_rate)
        self.posted_incidence = _check_rate(
            label + " posted_incidence",
            self.posted_incidence)

    @property
    def named_classes(self):
        return tuple(q.surcharge_class
                     for q in self.quoted_surcharges)

    @property
    def percentage_only(self):
        return (self.quote_total is None
                and self.billed_total is None
                and (self.posted_unexpected_rate
                     is not None
                     or self.posted_incidence
                     is not None))

    @property
    def measurable(self):
        # A row can produce an unexpected amount
        # only with both totals present. Line
        # items alone do not prove the totals,
        # and totals alone do not prove which
        # classes were unexpected.
        return (self.quote_total is not None
                and self.billed_total is not None)

    def basis_key(self):
        # Comparable history shares lane,
        # carrier, mode, currency, and unit.
        # Anything less is a different basis
        # wearing this quote's label.
        return (self.lane, self.carrier, self.mode,
                self.currency, self.unit_basis)

    def unexpected(self):
        """Unexpected surcharge money, or None.

        Returns (amount, lower_bound, detail).
        amount is None where the row is not
        measurable. lower_bound is True where a
        named class had no quoted amount, so its
        overage could not be measured. detail
        splits the amount into unnamed-class
        money and named-class overage money.
        """
        if not self.measurable:
            return None, False, None
        quoted = {q.surcharge_class: q.amount
                  for q in self.quoted_surcharges}
        unnamed = 0.0
        overage = 0.0
        lower_bound = False
        unnamed_classes = []
        overage_classes = []
        for item in self.billed_surcharges:
            name = item.surcharge_class
            if name not in quoted:
                unnamed += item.amount
                unnamed_classes.append(name)
            elif quoted[name] is None:
                if item.amount > HIT_EPSILON:
                    lower_bound = True
            elif item.amount > quoted[name]:
                overage += item.amount - quoted[name]
                overage_classes.append(name)
        detail = {
            "unnamed_class_money": unnamed,
            "named_class_overage_money": overage,
            "unnamed_classes": unnamed_classes,
            "overage_classes": overage_classes,
            "excluded_but_billed": [
                c for c in unnamed_classes
                if c in self.excluded_classes],
        }
        return unnamed + overage, lower_bound, detail

    def uplift(self):
        if not self.measurable:
            return None
        if self.quote_total == 0:
            return None
        return ((self.billed_total
                 - self.quote_total)
                / self.quote_total)

    def to_dict(self):
        return {
            "shipment_id": self.shipment_id,
            "lane": self.lane,
            "carrier": self.carrier,
            "mode": self.mode,
            "currency": self.currency,
            "quote_total": self.quote_total,
            "billed_total": self.billed_total,
            "base_quote": self.base_quote,
            "base_billed": self.base_billed,
            "quoted_surcharges": [
                q.to_dict()
                for q in self.quoted_surcharges],
            "billed_surcharges": [
                b.to_dict()
                for b in self.billed_surcharges],
            "excluded_classes":
                list(self.excluded_classes),
            "unknown_classes": (
                None if self.unknown_classes is None
                else list(self.unknown_classes)),
            "quote_date": self.quote_date,
            "ship_date": self.ship_date,
            "billed_date": self.billed_date,
            "source": self.source,
            "unit_basis": self.unit_basis,
            "posted_unexpected_rate":
                self.posted_unexpected_rate,
            "posted_incidence": self.posted_incidence,
        }


ROW_FIELDS = (
    "shipment_id", "lane", "carrier", "mode",
    "currency", "quote_total", "billed_total",
    "base_quote", "base_billed",
    "quoted_surcharges", "billed_surcharges",
    "excluded_classes", "unknown_classes",
    "quote_date", "ship_date", "billed_date",
    "source", "unit_basis",
    "posted_unexpected_rate", "posted_incidence",
)


def _as_row(row):
    if isinstance(row, ShipmentRow):
        return row
    if isinstance(row, dict):
        unknown = sorted(set(row) - set(ROW_FIELDS))
        if unknown:
            raise ValueError(
                "unknown row fields: %s"
                % ", ".join(unknown))
        return ShipmentRow(**row)
    raise ValueError(
        "row must be a ShipmentRow or dict")


@dataclass
class NextQuote(object):
    """A supplied next quote to price risk for.

    The interval is issued only against history
    matching lane, carrier, mode, currency, and
    unit basis exactly. quote_total is the
    amount the interval scales.
    """

    lane: str
    carrier: str
    mode: str
    quote_total: float
    currency: str = "USD"
    unit_basis: str = "per_shipment"
    quote_date: object = None

    def __post_init__(self):
        self.lane = _check_id("lane", self.lane)
        self.carrier = _check_id(
            "carrier", self.carrier)
        if self.mode not in MODES:
            raise ValueError(
                "mode must be one of %s"
                % ", ".join(MODES))
        self.quote_total = _check_number(
            "next quote_total", self.quote_total)
        self.currency = _check_currency(
            "currency", self.currency)
        if self.unit_basis not in UNIT_BASES:
            raise ValueError(
                "unit_basis must be one of %s"
                % ", ".join(UNIT_BASES))
        self.quote_date = _check_date(
            "next quote_date", self.quote_date)

    def basis_key(self):
        return (self.lane, self.carrier, self.mode,
                self.currency, self.unit_basis)

    def to_dict(self):
        return {
            "lane": self.lane,
            "carrier": self.carrier,
            "mode": self.mode,
            "quote_total": self.quote_total,
            "currency": self.currency,
            "unit_basis": self.unit_basis,
            "quote_date": self.quote_date,
        }


def _as_next_quote(value):
    if value is None:
        return None
    if isinstance(value, NextQuote):
        return value
    if isinstance(value, dict):
        allowed = ("lane", "carrier", "mode",
                   "quote_total", "currency",
                   "unit_basis", "quote_date")
        unknown = sorted(set(value) - set(allowed))
        if unknown:
            raise ValueError(
                "unknown next_quote fields: %s"
                % ", ".join(unknown))
        return NextQuote(**value)
    raise ValueError(
        "next_quote must be a NextQuote or dict")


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
        if key in ("complete_quote", "fleet_wide"):
            out[key] = _check_bool(
                "claimed " + key, value)
        elif key == "headline_label":
            out[key] = _check_id(
                "claimed headline_label", value)
        elif key == "predictable_within_pct":
            value = _check_number(
                "claimed predictable_within_pct",
                value)
            if value < 0.0:
                raise ValueError(
                    "claimed predictable_within_pct "
                    "must be at least 0")
            out[key] = value
        elif key == "max_unexpected_pct_of_quote":
            value = _check_number(
                "claimed max_unexpected_pct_of_quote",
                value)
            if value < 0.0:
                raise ValueError(
                    "claimed "
                    "max_unexpected_pct_of_quote "
                    "must be at least 0")
            out[key] = value
        else:
            out[key] = _check_rate(
                "claimed " + key, value)
            if out[key] is None:
                raise ValueError(
                    "claimed %s must be a number" % key)
    if "headline" in out and (
            "headline_label" not in out):
        raise ValueError(
            "claimed headline needs a "
            "headline_label: an unlabelled number "
            "cannot be checked for denominator "
            "conflation")
    if "headline_label" in out:
        label = (out["headline_label"].strip()
                 .lower().replace(" ", "_")
                 .replace("-", "_"))
        if label not in HEADLINE_LABELS:
            raise ValueError(
                "unknown headline_label %s; known "
                "labels: %s"
                % (out["headline_label"],
                   ", ".join(sorted(HEADLINE_LABELS))))
        out["headline_label"] = label
    if "predictable_coverage" in out and (
            "predictable_within_pct" not in out):
        raise ValueError(
            "claimed predictable_coverage needs "
            "predictable_within_pct")
    return out


@dataclass
class SurchargeHistory(object):
    """One supplied shipment history to audit.

    provenance states where the history came
    from: all_shipments, disputed_only,
    audited_only, or sampled. None means
    provenance was not supplied, which refuses
    prediction and cannot sign a fleet-wide
    claim. Row-level source, where supplied,
    must agree with it or the disagreement is
    named. fx_rates maps a currency to its
    rate into base_currency; without a rate
    for every currency present, mixed-currency
    money is never pooled. known_classes
    extends the recognized surcharge class
    registry for this run. baseline_rows,
    where supplied, are an earlier period used
    only for the Simpson mix-shift check.
    """

    name: str
    rows: list
    claimed: object = None
    next_quote: object = None
    provenance: object = None
    interval_coverage: float = (
        DEFAULT_INTERVAL_COVERAGE)
    base_currency: object = None
    fx_rates: object = None
    known_classes: tuple = ()
    baseline_rows: object = None
    synthetic: bool = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        self.synthetic = _check_bool(
            "synthetic", self.synthetic)
        self.rows = [_as_row(r) for r in self.rows]
        if not self.rows:
            raise ValueError("rows must not be empty")
        self.claimed = _as_claimed(self.claimed)
        self.next_quote = _as_next_quote(
            self.next_quote)
        if self.provenance is not None and (
                self.provenance
                not in PROVENANCE_SOURCES):
            raise ValueError(
                "provenance must be one of %s or "
                "None"
                % ", ".join(PROVENANCE_SOURCES))
        self.interval_coverage = _check_rate(
            "interval_coverage",
            self.interval_coverage)
        if self.interval_coverage is None or (
                self.interval_coverage <= 0.0
                or self.interval_coverage >= 1.0):
            raise ValueError(
                "interval_coverage must be "
                "between 0 and 1, exclusive")
        if self.base_currency is not None:
            self.base_currency = _check_currency(
                "base_currency", self.base_currency)
        if self.fx_rates is not None:
            if not isinstance(self.fx_rates, dict):
                raise ValueError(
                    "fx_rates must be a dict")
            rates = {}
            for currency, rate in (
                    self.fx_rates.items()):
                currency = _check_currency(
                    "fx_rates currency", currency)
                rate = _check_number(
                    "fx rate %s" % currency, rate)
                if rate <= 0.0:
                    raise ValueError(
                        "fx rate %s must be positive"
                        % currency)
                rates[currency] = rate
            self.fx_rates = rates
        self.known_classes = _as_class_list(
            "known_classes", self.known_classes) or ()
        if self.baseline_rows is not None:
            self.baseline_rows = [
                _as_row(r) for r in self.baseline_rows]
            if not self.baseline_rows:
                raise ValueError(
                    "baseline_rows must not be "
                    "empty when supplied")

    def recognized_classes(self):
        return (set(KNOWN_SURCHARGE_CLASSES)
                | set(self.known_classes))


# The brief's name for the auditor; the
# history class above is the thing audited.
SurchargeReceiptRun = SurchargeHistory


def _as_history(history):
    if isinstance(history, SurchargeHistory):
        return history
    if isinstance(history, dict):
        allowed = ("name", "rows", "claimed",
                   "next_quote", "provenance",
                   "interval_coverage",
                   "base_currency", "fx_rates",
                   "known_classes", "baseline_rows",
                   "synthetic")
        unknown = sorted(set(history) - set(allowed))
        if unknown:
            raise ValueError(
                "unknown history fields: %s"
                % ", ".join(unknown))
        return SurchargeHistory(**history)
    raise ValueError(
        "history must be a SurchargeHistory "
        "or dict")


def _ratio(numerator, denominator):
    if numerator is None or denominator is None:
        return None
    if denominator == 0:
        return None
    return numerator / float(denominator)


def wilson_interval(successes, trials, z=WILSON_Z):
    """Wilson score interval for a proportion.

    Returns (low, high), or None where there
    are no trials. Preferred over the normal
    approximation here because incidence is
    often near 0 or 1 and history is often
    small, exactly where the normal interval
    lies.
    """
    if trials is None or trials <= 0:
        return None
    p = successes / float(trials)
    denom = 1.0 + z * z / trials
    centre = (p + z * z / (2.0 * trials)) / denom
    half = (z * math.sqrt(
        p * (1.0 - p) / trials
        + z * z / (4.0 * trials * trials))
        / denom)
    return (max(0.0, centre - half),
            min(1.0, centre + half))


def quantile(values, q):
    """Empirical quantile, linear interpolation.

    The same definition the interval and the
    p90 figures use, stated so a reader can
    re-derive them. None on empty input.
    """
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = q * (len(ordered) - 1)
    low = int(math.floor(pos))
    high = int(math.ceil(pos))
    if low == high:
        return ordered[low]
    frac = pos - low
    return (ordered[low] * (1.0 - frac)
            + ordered[high] * frac)


def _mean(values):
    if not values:
        return None
    return sum(values) / float(len(values))


def _distribution(values):
    if not values:
        return {"n": 0, "mean": None,
                "median": None, "p90": None,
                "min": None, "max": None}
    return {
        "n": len(values),
        "mean": _mean(values),
        "median": quantile(values, 0.50),
        "p90": quantile(values, 0.90),
        "min": min(values),
        "max": max(values),
    }


def _fx_factor(history, currency):
    """Multiplier into the pooled currency.

    1.0 for the base currency, the supplied
    rate for others, None where conversion is
    impossible. A single-currency history needs
    no rates and pools in its own currency.
    """
    currencies = set(r.currency
                     for r in history.rows)
    if len(currencies) == 1:
        return 1.0
    base = history.base_currency
    if base is None or history.fx_rates is None:
        return None
    if currency == base:
        return 1.0
    return history.fx_rates.get(currency)


def _pooled_currency(history):
    currencies = set(r.currency
                     for r in history.rows)
    if len(currencies) == 1:
        return next(iter(currencies))
    return history.base_currency


def _row_measure(history, row):
    """Per-shipment measured quantities.

    Money is carried both as supplied and
    converted into the pooled currency where
    conversion exists; converted fields are
    None where it does not. Percentages of
    quote are currency-free and always
    computable on a measurable row with a
    positive quote.
    """
    unexpected, lower_bound, detail = (
        row.unexpected())
    factor = _fx_factor(history, row.currency)
    hit = None
    if unexpected is not None:
        hit = unexpected > HIT_EPSILON
    pct_of_quote = None
    if unexpected is not None and (
            row.quote_total not in (None, 0)):
        pct_of_quote = unexpected / row.quote_total
    return {
        "shipment_id": row.shipment_id,
        "lane": row.lane,
        "carrier": row.carrier,
        "mode": row.mode,
        "currency": row.currency,
        "measurable": row.measurable,
        "percentage_only": row.percentage_only,
        "quote_total": row.quote_total,
        "billed_total": row.billed_total,
        "unexpected": unexpected,
        "unexpected_lower_bound": lower_bound,
        "unexpected_detail": detail,
        "hit": hit,
        "unexpected_pct_of_quote": pct_of_quote,
        "uplift": row.uplift(),
        "fx_factor": factor,
        "quote_total_pooled": (
            None if row.quote_total is None
            or factor is None
            else row.quote_total * factor),
        "billed_total_pooled": (
            None if row.billed_total is None
            or factor is None
            else row.billed_total * factor),
        "unexpected_pooled": (
            None if unexpected is None
            or factor is None
            else unexpected * factor),
    }


def _group_stats(measures):
    """Incidence and magnitude over one group.

    Pooled money shares use only rows whose
    money converted into the pooled currency;
    incidence uses every measurable row,
    because a hit is currency-free.
    """
    measured = [m for m in measures
                if m["measurable"]]
    hits = [m for m in measured if m["hit"]]
    pcts = [m["unexpected_pct_of_quote"]
            for m in measured
            if m["unexpected_pct_of_quote"]
            is not None]
    hit_pcts = [m["unexpected_pct_of_quote"]
                for m in hits
                if m["unexpected_pct_of_quote"]
                is not None]
    uplifts = [m["uplift"] for m in measured
               if m["uplift"] is not None]
    quote_spend = sum(
        m["quote_total_pooled"] for m in measured
        if m["quote_total_pooled"] is not None)
    billed_spend = sum(
        m["billed_total_pooled"] for m in measured
        if m["billed_total_pooled"] is not None)
    unexpected_money = sum(
        m["unexpected_pooled"] for m in measured
        if m["unexpected_pooled"] is not None)
    money_rows = [m for m in measured
                  if m["unexpected_pooled"]
                  is not None]
    incidence = _ratio(len(hits), len(measured))
    wilson = wilson_interval(
        len(hits), len(measured))
    pct_dist = _distribution(pcts)
    hit_dist = _distribution(hit_pcts)
    uplift_dist = _distribution(uplifts)
    return {
        "shipments": len(measures),
        "measured": len(measured),
        "hits": len(hits),
        "surcharge_incidence": incidence,
        "incidence_wilson_95": (
            None if wilson is None else {
                "low": wilson[0],
                "high": wilson[1],
                "half_width":
                    (wilson[1] - wilson[0]) / 2.0,
            }),
        "unexpected_money": (
            unexpected_money if money_rows
            else None),
        "quoted_spend": (
            quote_spend if money_rows else None),
        "billed_spend": (
            billed_spend if money_rows else None),
        "unexpected_share_of_quote_spend":
            _ratio(unexpected_money, quote_spend)
            if money_rows else None,
        "unexpected_share_of_final_spend":
            _ratio(unexpected_money, billed_spend)
            if money_rows else None,
        "mean_unexpected_pct_of_quote":
            pct_dist["mean"],
        "median_unexpected_pct_of_quote":
            pct_dist["median"],
        "p90_unexpected_pct_of_quote":
            pct_dist["p90"],
        "max_unexpected_pct_of_quote":
            pct_dist["max"],
        "mean_unexpected_pct_of_quote_hit":
            hit_dist["mean"],
        "median_unexpected_pct_of_quote_hit":
            hit_dist["median"],
        "p90_unexpected_pct_of_quote_hit":
            hit_dist["p90"],
        "pooled_uplift": (
            _ratio(billed_spend - quote_spend,
                   quote_spend)
            if money_rows else None),
        "mean_uplift": uplift_dist["mean"],
        "median_uplift": uplift_dist["median"],
        "p90_uplift": uplift_dist["p90"],
        "unexpected_pct_distribution": pct_dist,
        "uplift_distribution": uplift_dist,
        "lower_bound_rows": sum(
            1 for m in measured
            if m["unexpected_lower_bound"]),
    }


def _breakdown(measures, key):
    groups = {}
    for measure in measures:
        groups.setdefault(
            measure[key], []).append(measure)
    return {name: _group_stats(groups[name])
            for name in sorted(groups)}


def _completeness(rows):
    """Quote completeness, class by class.

    Coverage is named classes over named plus
    excluded plus unknown, counted per
    shipment-class. Where completeness is
    unknown for a row (unknown_classes None),
    that row contributes no coverage and is
    counted separately: unknown completeness
    is not complete, and it is not zero
    coverage either. It is unknown.
    """
    named = 0
    excluded = 0
    unknown = 0
    unknown_rows = 0
    rows_with_unknown = 0
    excluded_but_billed = []
    per_class = {}
    for row in rows:
        for name in row.named_classes:
            named += 1
            entry = per_class.setdefault(name, {
                "named": 0, "excluded": 0,
                "unknown": 0, "billed": 0,
                "billed_unnamed": 0})
            entry["named"] += 1
        for name in row.excluded_classes:
            excluded += 1
            entry = per_class.setdefault(name, {
                "named": 0, "excluded": 0,
                "unknown": 0, "billed": 0,
                "billed_unnamed": 0})
            entry["excluded"] += 1
        if row.unknown_classes is None:
            unknown_rows += 1
        else:
            if row.unknown_classes:
                rows_with_unknown += 1
            for name in row.unknown_classes:
                unknown += 1
                entry = per_class.setdefault(name, {
                    "named": 0, "excluded": 0,
                    "unknown": 0, "billed": 0,
                    "billed_unnamed": 0})
                entry["unknown"] += 1
        for item in row.billed_surcharges:
            name = item.surcharge_class
            entry = per_class.setdefault(name, {
                "named": 0, "excluded": 0,
                "unknown": 0, "billed": 0,
                "billed_unnamed": 0})
            entry["billed"] += 1
            if name not in row.named_classes:
                entry["billed_unnamed"] += 1
            if name in row.excluded_classes:
                excluded_but_billed.append(
                    row.shipment_id)
    total = named + excluded + unknown
    return {
        "named_class_slots": named,
        "excluded_class_slots": excluded,
        "unknown_class_slots": unknown,
        "completeness_unknown_rows": unknown_rows,
        "rows_with_unknown_classes":
            rows_with_unknown,
        "quote_completeness_coverage":
            _ratio(named, total),
        "excluded_but_billed_shipments":
            sorted(set(excluded_but_billed)),
        "per_class": {name: per_class[name]
                      for name in sorted(per_class)},
    }


def _provenance(history):
    row_sources = sorted(set(
        r.source for r in history.rows
        if r.source is not None))
    dates = [r.billed_date or r.ship_date
             or r.quote_date
             for r in history.rows]
    dates = [d for d in dates if d is not None]
    return {
        "declared": history.provenance,
        "row_sources": row_sources,
        "window_start": min(dates) if dates else None,
        "window_end": max(dates) if dates else None,
        "dated_rows": len(dates),
        "rows": len(history.rows),
    }


def _stats(history):
    measures = [_row_measure(history, row)
                for row in history.rows]
    pooled = _group_stats(measures)
    by_lane = _breakdown(measures, "lane")
    by_carrier = _breakdown(measures, "carrier")
    by_mode = _breakdown(measures, "mode")
    # The average-of-percentages trap value,
    # computed so a supplied rollup can be
    # checked against it by name. It is never
    # reported as a rate in its own right.
    lane_rates = [
        g["surcharge_incidence"]
        for g in by_lane.values()
        if g["surcharge_incidence"] is not None
        and g["measured"] > 0]
    carrier_rates = [
        g["surcharge_incidence"]
        for g in by_carrier.values()
        if g["surcharge_incidence"] is not None
        and g["measured"] > 0]
    return {
        "pooled_currency": _pooled_currency(history),
        "currencies": sorted(set(
            r.currency for r in history.rows)),
        "pooled": pooled,
        "by_lane": by_lane,
        "by_carrier": by_carrier,
        "by_mode": by_mode,
        "completeness": _completeness(history.rows),
        "provenance": _provenance(history),
        "average_of_lane_incidence": _mean(lane_rates),
        "average_of_carrier_incidence":
            _mean(carrier_rates),
        "denominators": dict(RATE_DENOMINATORS),
        "measures": measures,
    }


def _coverage_backtest(rows, coverage):
    """Does the interval cover at its stated rate?

    In-sample coverage is reported as in-sample:
    quantiles fitted on the same shipments they
    are checked against cover by construction
    near the stated rate, so it proves little.
    The chronological holdout fits quantiles on
    the earliest 70 percent of comparable
    history and checks the latest 30 percent;
    that is the number that can fail. Holdout
    is None where dates or counts cannot
    support the split, never guessed.
    """
    uplifts = [r.uplift() for r in rows
               if r.uplift() is not None]
    if not uplifts:
        return {"in_sample_coverage": None,
                "holdout_coverage": None,
                "holdout_n": 0,
                "stated_coverage": coverage}
    tail = (1.0 - coverage) / 2.0
    low = quantile(uplifts, tail)
    high = quantile(uplifts, 1.0 - tail)
    inside = sum(1 for u in uplifts
                  if low <= u <= high)
    dated = sorted(
        (r for r in rows if r.uplift() is not None
         and (r.billed_date or r.ship_date
              or r.quote_date) is not None),
        key=lambda r: (r.billed_date or r.ship_date
                       or r.quote_date))
    holdout_coverage = None
    holdout_n = 0
    if len(dated) >= MIN_HISTORY_FOR_PREDICTION:
        split = int(len(dated) * 0.70)
        train = [r.uplift() for r in dated[:split]]
        test = [r.uplift() for r in dated[split:]]
        if train and test:
            t_low = quantile(train, tail)
            t_high = quantile(train, 1.0 - tail)
            holdout_n = len(test)
            holdout_coverage = (
                sum(1 for u in test
                    if t_low <= u <= t_high)
                / float(len(test)))
    return {
        "in_sample_coverage":
            inside / float(len(uplifts)),
        "holdout_coverage": holdout_coverage,
        "holdout_n": holdout_n,
        "stated_coverage": coverage,
        "uplift_low": low,
        "uplift_high": high,
    }


def predict_next_quote(history, next_quote=None):
    """Calibrated interval for a supplied quote.

    Issued only from comparable supplied
    history: same lane, carrier, mode,
    currency, and unit basis, at least
    MIN_HISTORY_FOR_PREDICTION measurable
    shipments, provenance declared as
    all_shipments or sampled with a dated
    window. Every refusal is named and the
    interval stays None; a refused prediction
    is a finding, not a zero-width interval.
    """
    history = _as_history(history)
    quote = (_as_next_quote(next_quote)
             if next_quote is not None
             else history.next_quote)
    if quote is None:
        return None
    comparable = [
        r for r in history.rows
        if r.basis_key() == quote.basis_key()
        and r.measurable]
    provenance = _provenance(history)
    refusals = []
    if history.provenance is None:
        refusals.append(
            "prediction refused: history "
            "provenance missing; an interval "
            "without provenance (history size, "
            "basis, time window) is a guess "
            "wearing calibration")
    elif history.provenance in SELECTED_SOURCES:
        refusals.append(
            "prediction refused: history "
            "provenance is %s; shipments selected "
            "because they were disputed or "
            "audited cannot calibrate the next "
            "ordinary quote"
            % history.provenance)
    if provenance["window_start"] is None:
        refusals.append(
            "prediction refused: history carries "
            "no dates, so its time window is "
            "unknown and staleness cannot be "
            "judged")
    if len(comparable) < MIN_HISTORY_FOR_PREDICTION:
        # Name the basis mismatch precisely
        # where one exists: history on other
        # lanes or carriers is not comparable
        # history, however much of it there is.
        same_lane = [r for r in history.rows
                     if r.lane == quote.lane]
        mismatches = []
        if history.rows and not same_lane:
            mismatches.append(
                "no history on lane %s" % quote.lane)
        else:
            for index, field_name in enumerate(
                    ("lane", "carrier", "mode",
                     "currency", "unit_basis")):
                values = sorted(set(
                    r.basis_key()[index]
                    for r in history.rows
                    if r.measurable))
                wanted = quote.basis_key()[index]
                if values and wanted not in values:
                    mismatches.append(
                        "%s %s absent from history "
                        "(history has %s)"
                        % (field_name, wanted,
                           ", ".join(values)))
        refusals.append(
            "prediction refused: %d comparable "
            "shipments on basis lane=%s "
            "carrier=%s mode=%s currency=%s "
            "unit=%s, below the minimum %d%s"
            % (len(comparable), quote.lane,
               quote.carrier, quote.mode,
               quote.currency, quote.unit_basis,
               MIN_HISTORY_FOR_PREDICTION,
               ("; basis mismatch: "
                + "; ".join(mismatches))
               if mismatches else ""))
    if quote.quote_total <= 0:
        refusals.append(
            "prediction refused: next quote total "
            "%.2f is not positive, so an interval "
            "scaled from it is meaningless"
            % quote.quote_total)
    basis = {
        "lane": quote.lane,
        "carrier": quote.carrier,
        "mode": quote.mode,
        "currency": quote.currency,
        "unit_basis": quote.unit_basis,
        "comparable_n": len(comparable),
        "history_n": len(history.rows),
        "provenance": history.provenance,
        "window_start": provenance["window_start"],
        "window_end": provenance["window_end"],
    }
    if refusals:
        return {
            "issued": False,
            "interval": None,
            "uplift_interval": None,
            "unexpected_pct_interval": None,
            "refusals": refusals,
            "basis": basis,
            "coverage_backtest": None,
        }
    coverage = history.interval_coverage
    tail = (1.0 - coverage) / 2.0
    uplifts = [r.uplift() for r in comparable
               if r.uplift() is not None]
    unexpected_pcts = []
    for row in comparable:
        amount, _lb, _detail = row.unexpected()
        if amount is not None and row.quote_total:
            unexpected_pcts.append(
                amount / row.quote_total)
    uplift_low = quantile(uplifts, tail)
    uplift_high = quantile(uplifts, 1.0 - tail)
    hits = sum(
        1 for r in comparable
        if (r.unexpected()[0] or 0.0) > HIT_EPSILON)
    return {
        "issued": True,
        "interval": {
            "low": quote.quote_total
                   * (1.0 + uplift_low),
            "high": quote.quote_total
                    * (1.0 + uplift_high),
            "currency": quote.currency,
            "coverage": coverage,
        },
        "uplift_interval": {
            "low": uplift_low,
            "high": uplift_high,
            "coverage": coverage,
        },
        "unexpected_pct_interval": {
            "low": quantile(unexpected_pcts, tail),
            "high": quantile(
                unexpected_pcts, 1.0 - tail),
            "coverage": coverage,
        },
        "comparable_incidence":
            _ratio(hits, len(comparable)),
        "refusals": [],
        "basis": basis,
        "coverage_backtest": _coverage_backtest(
            comparable, coverage),
    }


def _row_blocks_reviews(history, stats, blocks,
                        reviews):
    recognized = history.recognized_classes()
    seen_ids = {}
    for row in history.rows:
        seen_ids.setdefault(
            row.shipment_id, []).append(row)
    for shipment_id in sorted(seen_ids):
        if len(seen_ids[shipment_id]) > 1:
            blocks.append(
                "duplicate shipment_id %s appears "
                "%d times: the same shipment "
                "counted twice moves every "
                "denominator"
                % (shipment_id,
                   len(seen_ids[shipment_id])))
    for row in history.rows:
        label = "shipment %s" % row.shipment_id
        for name in ("quote_total", "billed_total",
                     "base_quote", "base_billed"):
            value = getattr(row, name)
            if value is not None and value < 0:
                blocks.append(
                    "%s has negative %s %.2f"
                    % (label, name, value))
        if (row.quote_total is not None
                and row.quote_total == 0):
            blocks.append(
                "%s has a zero quote total: "
                "percentages of quote are "
                "undefined, not zero" % label)
        for item in row.billed_surcharges:
            if item.amount < 0:
                blocks.append(
                    "%s bills negative surcharge "
                    "%s %.2f: a credit wearing a "
                    "surcharge label"
                    % (label, item.surcharge_class,
                       item.amount))
            if item.surcharge_class not in recognized:
                reviews.append(
                    "%s bills unrecognized surcharge "
                    "class %s: money the receipt "
                    "cannot name is reported, not "
                    "bucketed; extend known_classes "
                    "if the class is real"
                    % (label, item.surcharge_class))
        for quoted in row.quoted_surcharges:
            if (quoted.amount is not None
                    and quoted.amount < 0):
                blocks.append(
                    "%s quotes negative surcharge "
                    "%s %.2f"
                    % (label, quoted.surcharge_class,
                       quoted.amount))
            if quoted.surcharge_class not in recognized:
                reviews.append(
                    "%s quotes unrecognized "
                    "surcharge class %s"
                    % (label, quoted.surcharge_class))
        # Total reconciliation: billed total must
        # equal base billed plus billed line
        # items, and quote total base quote plus
        # quoted amounts, where the parts are
        # supplied. A total that does not
        # reconcile hides money somewhere.
        if (row.billed_total is not None
                and row.base_billed is not None):
            parts = row.base_billed + sum(
                b.amount for b in row.billed_surcharges)
            tolerance = max(
                TOTAL_TOLERANCE_ABS,
                TOTAL_TOLERANCE_REL
                * abs(row.billed_total))
            if abs(parts - row.billed_total) > tolerance:
                blocks.append(
                    "%s billed total %.2f does not "
                    "reconcile: base_billed %.2f "
                    "plus billed surcharges %.2f "
                    "is %.2f, off by %.2f"
                    % (label, row.billed_total,
                       row.base_billed,
                       parts - row.base_billed,
                       parts,
                       parts - row.billed_total))
        if (row.quote_total is not None
                and row.base_quote is not None
                and all(q.amount is not None
                        for q in row.quoted_surcharges)):
            parts = row.base_quote + sum(
                q.amount for q in row.quoted_surcharges)
            tolerance = max(
                TOTAL_TOLERANCE_ABS,
                TOTAL_TOLERANCE_REL
                * abs(row.quote_total))
            if abs(parts - row.quote_total) > tolerance:
                blocks.append(
                    "%s quote total %.2f does not "
                    "reconcile: base_quote %.2f "
                    "plus quoted surcharges %.2f "
                    "is %.2f, off by %.2f"
                    % (label, row.quote_total,
                       row.base_quote,
                       parts - row.base_quote,
                       parts,
                       parts - row.quote_total))
        dates = [(name, getattr(row, name))
                 for name in ("quote_date",
                              "ship_date",
                              "billed_date")
                 if getattr(row, name) is not None]
        for (name_a, date_a), (name_b, date_b) in zip(
                dates, dates[1:]):
            if date_b < date_a:
                blocks.append(
                    "%s dates out of order: %s %s "
                    "is before %s %s"
                    % (label, name_b, date_b,
                       name_a, date_a))
        if row.percentage_only:
            reviews.append(
                "%s is percentage-only (posted rate, "
                "no totals): it cannot be "
                "recomputed or pooled, and its "
                "count-based quantities stay None"
                % label)
        elif not row.measurable:
            reviews.append(
                "%s is not measurable (quote_total "
                "or billed_total missing): excluded "
                "from every denominator" % label)
    pooled = stats["pooled"]
    if pooled["lower_bound_rows"]:
        reviews.append(
            "%d measured shipments name a surcharge "
            "class in the quote without a quoted "
            "amount and were billed on it: their "
            "unexpected amount is a lower bound, "
            "so pooled unexpected money understates "
            "by an unknown amount"
            % pooled["lower_bound_rows"])


def _set_blocks_reviews(history, stats, blocks,
                        reviews):
    pooled = stats["pooled"]
    currencies = stats["currencies"]
    if len(currencies) > 1:
        missing = [c for c in currencies
                   if _fx_factor(history, c) is None]
        if missing:
            blocks.append(
                "currency mixing without a "
                "conversion basis: history spans "
                "%s and no fx rate into a base "
                "currency was supplied for %s; "
                "money in different currencies is "
                "never pooled raw"
                % (", ".join(currencies),
                   ", ".join(missing)))
        else:
            reviews.append(
                "history spans %s, pooled in %s at "
                "supplied fx rates; the receipt "
                "cannot verify those rates"
                % (", ".join(currencies),
                   stats["pooled_currency"]))
    provenance = stats["provenance"]
    if history.provenance is None:
        reviews.append(
            "history provenance not supplied: the "
            "receipt cannot tell whether these "
            "shipments are all shipments or a "
            "selected subset, so no fleet-wide "
            "claim or prediction can sign")
    elif history.provenance in SELECTED_SOURCES:
        reviews.append(
            "selection bias: history provenance is "
            "%s; incidence and magnitude describe "
            "the selected shipments only and "
            "cannot sign a fleet-wide claim"
            % history.provenance)
    row_sources = provenance["row_sources"]
    if (history.provenance is not None
            and row_sources
            and set(row_sources)
            != {history.provenance}):
        reviews.append(
            "provenance disagreement: history "
            "declares %s but rows carry source "
            "%s"
            % (history.provenance,
               ", ".join(row_sources)))
    if len(row_sources) > 1:
        reviews.append(
            "mixed row provenance %s: pooled "
            "figures blend differently selected "
            "shipments"
            % ", ".join(row_sources))
    measured = pooled["measured"]
    if measured == 0:
        message = (
            "no measurable shipments: every "
            "quantity is None and no claim can "
            "sign")
        if history.claimed:
            blocks.append(message)
        else:
            reviews.append(message)
    elif measured < MIN_SHIPMENTS_FOR_STABLE_INCIDENCE:
        wilson = pooled["incidence_wilson_95"]
        reviews.append(
            "small-n incidence: %d measured "
            "shipments, incidence %.3f with Wilson "
            "95 percent interval [%.3f, %.3f] "
            "(half-width %.3f); a headline on this "
            "history is a range wearing a point "
            "estimate"
            % (measured,
               pooled["surcharge_incidence"],
               wilson["low"], wilson["high"],
               wilson["half_width"]))
    # Masking: pooled incidence hiding a hot
    # lane or carrier.
    claim_present = bool(history.claimed)
    for dimension in ("by_lane", "by_carrier"):
        kind = ("lane" if dimension == "by_lane"
                else "carrier")
        for name in sorted(stats[dimension]):
            group = stats[dimension][name]
            incidence = group["surcharge_incidence"]
            pooled_incidence = (
                pooled["surcharge_incidence"])
            if (incidence is None
                    or pooled_incidence is None
                    or group["measured"]
                    < MASKING_MIN_GROUP):
                continue
            gap = incidence - pooled_incidence
            ratio = (incidence / pooled_incidence
                     if pooled_incidence > 0
                     else None)
            if gap >= MASKING_GAP and (
                    ratio is None
                    or ratio >= MASKING_RATIO):
                message = (
                    "masking: %s %s incidence %.3f "
                    "over %d shipments clears pooled "
                    "incidence %.3f by %.3f%s; the "
                    "pool hides this %s"
                    % (kind, name, incidence,
                       group["measured"],
                       pooled_incidence, gap,
                       (" (%.1fx)" % ratio)
                       if ratio else "", kind))
                if (claim_present
                        and group["measured"]
                        >= MASKING_BLOCK_MIN_GROUP
                        and gap >= MASKING_BLOCK_GAP):
                    blocks.append(
                        message + ", and a claim is "
                        "being signed over the pool")
                else:
                    reviews.append(message)
    completeness = stats["completeness"]
    if completeness["completeness_unknown_rows"]:
        reviews.append(
            "quote completeness unknown for %d "
            "shipments (unknown_classes not "
            "supplied): completeness coverage "
            "excludes them and no complete-quote "
            "claim can sign over them"
            % completeness[
                "completeness_unknown_rows"])
    if completeness["excluded_but_billed_shipments"]:
        reviews.append(
            "excluded classes were billed on %d "
            "shipments (%s): the quote excluded "
            "money the bill then charged"
            % (len(completeness[
                   "excluded_but_billed_shipments"]),
               ", ".join(completeness[
                   "excluded_but_billed_shipments"][:5])))
    _simpson(history, stats, blocks, reviews)


def _simpson(history, stats, blocks, reviews):
    """Mix-shift masking against a baseline.

    Pooled incidence can improve while every
    lane gets worse, purely because volume
    shifted to a cooler lane. That improvement
    is mix, not performance, and is named.
    Without baseline rows the check is absent,
    never guessed.
    """
    if history.baseline_rows is None:
        return
    baseline = SurchargeHistory(
        name=history.name + "/baseline",
        rows=history.baseline_rows,
        provenance=history.provenance,
        synthetic=history.synthetic)
    base_stats = _stats(baseline)
    pooled_now = stats["pooled"][
        "surcharge_incidence"]
    pooled_base = base_stats["pooled"][
        "surcharge_incidence"]
    if pooled_now is None or pooled_base is None:
        return
    common = [lane for lane in stats["by_lane"]
              if lane in base_stats["by_lane"]
              and stats["by_lane"][lane]["measured"]
              >= MASKING_MIN_GROUP
              and base_stats["by_lane"][lane][
                  "measured"] >= MASKING_MIN_GROUP]
    if len(common) < 2:
        return
    worsened = [
        lane for lane in common
        if stats["by_lane"][lane][
            "surcharge_incidence"]
        > base_stats["by_lane"][lane][
            "surcharge_incidence"] + MAX_CLAIM_GAP]
    improved = [
        lane for lane in common
        if stats["by_lane"][lane][
            "surcharge_incidence"]
        < base_stats["by_lane"][lane][
            "surcharge_incidence"] - MAX_CLAIM_GAP]
    if (pooled_now < pooled_base - MAX_CLAIM_GAP
            and worsened and not improved):
        reviews.append(
            "Simpson mix shift: pooled incidence "
            "improved %.3f to %.3f while every "
            "comparable lane worsened or held "
            "(%s); the improvement is volume mix, "
            "not surcharge performance"
            % (pooled_base, pooled_now,
               ", ".join(sorted(worsened))))
    elif (pooled_now > pooled_base + MAX_CLAIM_GAP
            and improved and not worsened):
        reviews.append(
            "Simpson mix shift: pooled incidence "
            "worsened %.3f to %.3f while every "
            "comparable lane improved or held "
            "(%s); the worsening is volume mix"
            % (pooled_base, pooled_now,
               ", ".join(sorted(improved))))


def _claim_value(stats, label):
    if label == "quote_completeness_coverage":
        return stats["completeness"][
            "quote_completeness_coverage"]
    return stats["pooled"].get(label)


def _conflation_note(label, claimed_value, stats):
    """Name the denominator a headline really is.

    If the claimed value matches a different
    recomputed quantity within rounding while
    missing its labelled quantity, the headline
    is that other quantity wearing this label.
    """
    matches = []
    for other in sorted(RATE_DENOMINATORS):
        if other == label:
            continue
        value = _claim_value(stats, other)
        if value is None:
            continue
        if abs(claimed_value - value) <= MAX_CLAIM_GAP:
            matches.append(
                "%s (%s) = %.4f"
                % (other, RATE_DENOMINATORS[other],
                   value))
    if matches:
        return (
            "; the claimed value matches %s, so "
            "this is denominator conflation, not "
            "rounding" % "; ".join(matches))
    return ""


def _check_rate_claim(name, label, claimed_value,
                      stats, blocks, reviews):
    measured = _claim_value(stats, label)
    if measured is None:
        blocks.append(
            "claim %s %.4f cannot sign: %s (%s) is "
            "undefined on the supplied history "
            "(None, not zero); a percentage-only "
            "or unmeasurable history cannot sign "
            "a recomputed claim"
            % (name, claimed_value, label,
               RATE_DENOMINATORS[label]))
        return
    gap = claimed_value - measured
    if abs(gap) > MAX_CLAIM_GAP:
        blocks.append(
            "claim %s %.4f does not match "
            "recomputed %s (%s) %.4f, gap %+.4f "
            "beyond the %.3f rounding bar%s"
            % (name, claimed_value, label,
               RATE_DENOMINATORS[label], measured,
               gap, MAX_CLAIM_GAP,
               _conflation_note(
                   label, claimed_value, stats)))


def _claim_checks(history, stats, prediction,
                  blocks, reviews):
    claimed = history.claimed
    if not claimed:
        return
    pooled = stats["pooled"]
    if "headline" in claimed:
        _check_rate_claim(
            "headline[%s]"
            % claimed["headline_label"],
            claimed["headline_label"],
            claimed["headline"], stats, blocks,
            reviews)
    if "surcharge_risk_rate" in claimed:
        _check_rate_claim(
            "surcharge_risk_rate",
            "surcharge_incidence",
            claimed["surcharge_risk_rate"], stats,
            blocks, reviews)
    if "pooled_incidence" in claimed:
        value = claimed["pooled_incidence"]
        measured = pooled["surcharge_incidence"]
        if measured is None:
            blocks.append(
                "claim pooled_incidence %.4f cannot "
                "sign: no measurable shipments"
                % value)
        elif abs(value - measured) > MAX_CLAIM_GAP:
            note = ""
            for trap_name in (
                    "average_of_lane_incidence",
                    "average_of_carrier_incidence"):
                trap = stats[trap_name]
                if (trap is not None
                        and abs(value - trap)
                        <= MAX_CLAIM_GAP):
                    note = (
                        "; the claimed value matches "
                        "the %s %.4f, the "
                        "average-of-percentages trap: "
                        "a small hot lane counts the "
                        "same as a large cool one, so "
                        "the rollup must be "
                        "count-weighted hits over "
                        "shipments"
                        % (trap_name.replace("_", " "),
                           trap))
                    break
            blocks.append(
                "claim pooled_incidence %.4f does "
                "not match count-weighted incidence "
                "(shipments hit / shipments "
                "measured) %.4f, gap %+.4f%s"
                % (value, measured,
                   value - measured, note))
    if claimed.get("complete_quote"):
        completeness = stats["completeness"]
        problems = []
        if completeness["unknown_class_slots"]:
            problems.append(
                "%d unknown class slots across %d "
                "shipments"
                % (completeness[
                       "unknown_class_slots"],
                   completeness[
                       "rows_with_unknown_classes"]))
        if completeness["completeness_unknown_rows"]:
            problems.append(
                "completeness unknown for %d "
                "shipments"
                % completeness[
                    "completeness_unknown_rows"])
        if completeness[
                "excluded_but_billed_shipments"]:
            problems.append(
                "excluded classes billed on %d "
                "shipments"
                % len(completeness[
                    "excluded_but_billed_shipments"]))
        if problems:
            blocks.append(
                "claim complete_quote cannot sign: "
                + "; ".join(problems)
                + "; a quote with unknown or "
                "excluded-then-billed classes is "
                "not a complete quote")
        elif pooled["hits"]:
            reviews.append(
                "claim complete_quote: every class "
                "was named, yet %d of %d shipments "
                "still carried unexpected money "
                "from named-class overage; the "
                "quote was complete in classes, "
                "not in amounts"
                % (pooled["hits"], pooled["measured"]))
    if claimed.get("fleet_wide"):
        if history.provenance is None:
            blocks.append(
                "claim fleet_wide cannot sign: "
                "history provenance missing, so "
                "there is no evidence these "
                "shipments represent the fleet")
        elif history.provenance in SELECTED_SOURCES:
            blocks.append(
                "claim fleet_wide cannot sign: "
                "history provenance is %s; "
                "selection bias means the selected "
                "shipments cannot speak for the "
                "fleet" % history.provenance)
    if "max_unexpected_pct_of_quote" in claimed:
        measured = pooled[
            "max_unexpected_pct_of_quote"]
        value = claimed["max_unexpected_pct_of_quote"]
        if measured is None:
            blocks.append(
                "claim max_unexpected_pct_of_quote "
                "%.4f cannot sign: undefined on "
                "the supplied history" % value)
        elif measured > value + MAX_CLAIM_GAP:
            blocks.append(
                "claim max_unexpected_pct_of_quote "
                "%.4f is breached: realized maximum "
                "unexpected percentage of quote is "
                "%.4f" % (value, measured))
    if "predictable_within_pct" in claimed:
        within = claimed["predictable_within_pct"]
        coverage = claimed.get(
            "predictable_coverage",
            DEFAULT_PREDICTABLE_COVERAGE)
        uplifts = [m["uplift"]
                   for m in stats["measures"]
                   if m["uplift"] is not None]
        if not uplifts:
            blocks.append(
                "claim predictable_within_pct %.4f "
                "cannot sign: no measurable uplift "
                "history to backtest against"
                % within)
        else:
            realized = (
                sum(1 for u in uplifts
                    if abs(u) <= within)
                / float(len(uplifts)))
            if realized < coverage - MAX_COVERAGE_SHORTFALL:
                blocks.append(
                    "claim predictable within %.1f "
                    "percent at %.0f percent "
                    "coverage fails its backtest: "
                    "realized coverage on %d "
                    "shipments is %.3f, shortfall "
                    "%.3f beyond the %.3f bar"
                    % (within * 100.0,
                       coverage * 100.0,
                       len(uplifts), realized,
                       coverage - realized,
                       MAX_COVERAGE_SHORTFALL))
            elif realized < coverage:
                reviews.append(
                    "claim predictable within %.1f "
                    "percent: realized coverage %.3f "
                    "is under the claimed %.3f but "
                    "within the shortfall bar"
                    % (within * 100.0, realized,
                       coverage))
        if prediction is not None and (
                not prediction["issued"]):
            blocks.append(
                "claim predictable_within_pct is "
                "asserted while the calibrated "
                "interval was refused: %s"
                % "; ".join(prediction["refusals"]))
    if (pooled["measured"]
            and pooled["measured"]
            < MIN_SHIPMENTS_FOR_STABLE_INCIDENCE
            and any(k in claimed for k in (
                "headline", "surcharge_risk_rate",
                "pooled_incidence"))):
        wilson = pooled["incidence_wilson_95"]
        if wilson["half_width"] > MAX_WILSON_HALF_WIDTH:
            reviews.append(
                "headline claim rests on %d "
                "shipments with Wilson half-width "
                "%.3f above the %.3f signing bar: "
                "the claim is inside a wide "
                "interval, not established"
                % (pooled["measured"],
                   wilson["half_width"],
                   MAX_WILSON_HALF_WIDTH))


@dataclass
class SurchargeReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK.
    blocks and reviews are named findings:
    plain strings carrying the shipments,
    counts, and denominators behind them, so
    a reader can re-check every line against
    the supplied history. stats carries every
    recomputed quantity with its denominator;
    prediction is the calibrated interval or
    its named refusal, or None where no next
    quote was supplied.
    """

    name: str
    verdict: str
    synthetic: bool
    claimed: dict
    stats: dict
    prediction: object
    blocks: list = field(default_factory=list)
    reviews: list = field(default_factory=list)

    def to_dict(self):
        stats = dict(self.stats)
        measures = stats.pop("measures", [])
        return {
            "name": self.name,
            "verdict": self.verdict,
            "synthetic": self.synthetic,
            "claimed": dict(self.claimed),
            "stats": stats,
            "measures": measures,
            "prediction": self.prediction,
            "blocks": list(self.blocks),
            "reviews": list(self.reviews),
            "prior_art": [
                dict(entry)
                for entry in PRIOR_ART_REGISTRY],
        }

    def __getitem__(self, key):
        return self.to_dict()[key]


def audit_surcharge_history(history):
    """Audit one supplied history, return receipt.

    Verdict is BLOCK when any block fires, else
    REVIEW when any review fires, else READY.
    A refused prediction reviews on its own
    (the history cannot calibrate the quote)
    and blocks only where a predictability
    claim is asserted over the refusal.
    """
    history = _as_history(history)
    stats = _stats(history)
    prediction = predict_next_quote(history)
    blocks = []
    reviews = []
    _row_blocks_reviews(history, stats, blocks,
                        reviews)
    _set_blocks_reviews(history, stats, blocks,
                        reviews)
    _claim_checks(history, stats, prediction,
                  blocks, reviews)
    if prediction is not None and (
            not prediction["issued"]
            and "predictable_within_pct"
            not in history.claimed):
        for refusal in prediction["refusals"]:
            reviews.append(refusal)
    if (prediction is not None
            and prediction["issued"]):
        backtest = prediction["coverage_backtest"]
        holdout = backtest["holdout_coverage"]
        stated = backtest["stated_coverage"]
        if (holdout is not None
                and holdout
                < stated - MAX_COVERAGE_SHORTFALL
                - 0.10):
            reviews.append(
                "calibrated interval holdout "
                "coverage %.3f over %d shipments "
                "runs well under its stated %.3f "
                "coverage: the history is drifting "
                "or the basis is wider than the "
                "interval admits"
                % (holdout, backtest["holdout_n"],
                   stated))
    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    return SurchargeReceipt(
        name=history.name,
        verdict=verdict,
        synthetic=history.synthetic,
        claimed=dict(history.claimed),
        stats=stats,
        prediction=prediction,
        blocks=blocks,
        reviews=reviews)


# Family-style alias: audit_run(history).
audit_run = audit_surcharge_history


def lane_breakdown(history):
    """Per-lane incidence and magnitude.

    Count-weighted within each lane; the pooled
    figure is never the average of these.
    """
    history = _as_history(history)
    return _stats(history)["by_lane"]


def carrier_breakdown(history):
    history = _as_history(history)
    return _stats(history)["by_carrier"]


def compare_histories(histories, baseline=None):
    """Delta histories against a baseline.

    Deltas are withheld where provenance or
    currency basis differs: incidence over
    disputed shipments minus incidence over all
    shipments is selection wearing a trend
    costume.
    """
    histories = [_as_history(h) for h in histories]
    if not histories:
        return []
    base = (_as_history(baseline)
            if baseline is not None else histories[0])
    base_receipt = audit_surcharge_history(base)
    out = []
    for history in histories:
        receipt = audit_surcharge_history(history)
        comparable = (
            history.provenance == base.provenance
            and receipt.stats["currencies"]
            == base_receipt.stats["currencies"])
        entry = {
            "name": history.name,
            "verdict": receipt.verdict,
            "baseline": base.name,
            "comparable": comparable,
            "deltas": None,
            "refusal": None,
        }
        if comparable:
            deltas = {}
            for key in (
                    "surcharge_incidence",
                    "unexpected_share_of_quote_spend",
                    "mean_unexpected_pct_of_quote",
                    "pooled_uplift"):
                mine = receipt.stats["pooled"][key]
                theirs = base_receipt.stats[
                    "pooled"][key]
                deltas[key] = (
                    None if mine is None
                    or theirs is None
                    else mine - theirs)
            entry["deltas"] = deltas
        else:
            entry["refusal"] = (
                "cross-basis comparison refused: "
                "provenance %r and currencies %s "
                "do not match baseline provenance "
                "%r and currencies %s"
                % (history.provenance,
                   receipt.stats["currencies"],
                   base.provenance,
                   base_receipt.stats["currencies"]))
        out.append(entry)
    return out


def _synthetic_rows(prefix, count, hits,
                    lane="port_aurora_to_eastvale",
                    carrier="Aurora Freight Lines",
                    mode="ocean", currency="USD",
                    quote_total=1000.0,
                    unexpected_amount=40.0,
                    source="all_shipments",
                    unknown_classes=(),
                    excluded_classes=(),
                    start_index=0):
    """Deterministic synthetic shipment rows.

    Invented carrier and lane. Every quote
    names fuel at 50 on a 950 base (scaled to
    quote_total); hit shipments are billed an
    unnamed detention surcharge on top. Hit
    placement is evenly spread, not random, so
    reference numbers are stable run to run.
    """
    rows = []
    base = quote_total - 50.0
    for offset in range(count):
        index = start_index + offset
        # Even spread: hit when the cumulative
        # hit quota crosses an integer.
        is_hit = (
            int((offset + 1) * hits / float(count))
            > int(offset * hits / float(count))
            if count else False)
        amount = unexpected_amount
        if callable(amount):
            amount = amount(offset)
        billed_items = [("fuel", 50.0)]
        billed_total = quote_total
        if is_hit:
            billed_items.append(
                ("detention", amount))
            billed_total = quote_total + amount
        month = 1 + (index // 28) % 12
        day = 1 + index % 28
        date = "2026-%02d-%02d" % (month, day)
        rows.append(ShipmentRow(
            shipment_id="%s-%03d" % (prefix, index),
            lane=lane, carrier=carrier, mode=mode,
            currency=currency,
            quote_total=quote_total,
            billed_total=billed_total,
            base_quote=base, base_billed=base,
            quoted_surcharges=[("fuel", 50.0)],
            billed_surcharges=billed_items,
            excluded_classes=excluded_classes,
            unknown_classes=unknown_classes,
            quote_date=date, ship_date=date,
            billed_date=date, source=source))
    return rows


def reference_runs():
    """Synthetic reference histories, one per arm.

    Labelled synthetic, invented carriers and
    lanes. The conflation arm mirrors the
    Ship4wd survey incidence magnitude (about
    77 percent hit) as context only; no arm is
    a measurement of any real shipper.
    """
    clean_rows = _synthetic_rows(
        "clean", 60, 12,
        unexpected_amount=lambda i: 20.0 + (i % 5) * 10.0)
    conflation_rows = _synthetic_rows(
        "conflation", 100, 77,
        unexpected_amount=20.0)
    incomplete_rows = _synthetic_rows(
        "incomplete", 40, 4,
        unknown_classes=("demurrage", "storage"))
    small_history_rows = _synthetic_rows(
        "smallhist", 12, 3)
    basis_rows = _synthetic_rows(
        "basis", 60, 12)
    no_provenance_rows = _synthetic_rows(
        "noprov", 60, 12, source=None)
    calibrated_rows = _synthetic_rows(
        "calibrated", 80, 40,
        unexpected_amount=lambda i: (i % 5) * 20.0)
    masking_rows = (
        _synthetic_rows(
            "cool", 80, 8,
            lane="port_aurora_to_eastvale")
        + _synthetic_rows(
            "hot", 20, 18,
            lane="port_aurora_to_northfield",
            start_index=100))
    disputed_rows = _synthetic_rows(
        "disputed", 50, 45, source="disputed_only")
    inconsistent_rows = _synthetic_rows(
        "inconsistent", 40, 8)
    # Break reconciliation on three rows: the
    # billed total no longer equals base plus
    # line items.
    for row in inconsistent_rows[:3]:
        row.billed_total += 75.0
    small_n_rows = _synthetic_rows(
        "smalln", 8, 6)
    percentage_rows = [
        ShipmentRow(
            shipment_id="pct-%03d" % i,
            lane="port_aurora_to_eastvale",
            carrier="Aurora Freight Lines",
            mode="ocean", currency="USD",
            posted_unexpected_rate=0.05,
            posted_incidence=0.20,
            source="all_shipments")
        for i in range(10)]
    average_rows = (
        _synthetic_rows("big", 90, 9,
                        lane="port_aurora_to_eastvale")
        + _synthetic_rows(
            "small", 10, 9,
            lane="port_aurora_to_northfield",
            start_index=200))
    currency_rows = (
        _synthetic_rows("usd", 40, 8, currency="USD")
        + _synthetic_rows(
            "eur", 40, 8, currency="EUR",
            start_index=300))
    next_quote = NextQuote(
        lane="port_aurora_to_eastvale",
        carrier="Aurora Freight Lines",
        mode="ocean", quote_total=1000.0,
        currency="USD", quote_date="2026-12-29")
    return [
        SurchargeHistory(
            name="clean_history", rows=clean_rows,
            claimed={
                "headline": 0.20,
                "headline_label":
                    "surcharge_incidence",
                "fleet_wide": True,
            },
            next_quote=next_quote,
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="denominator_conflation",
            rows=conflation_rows,
            claimed={
                # 77 hits of 20 on 100 quotes of
                # 1000: unexpected share of quoted
                # spend is 0.0154, incidence is
                # 0.77. The headline wears the
                # spend share under the incidence
                # label.
                "headline": 0.0154,
                "headline_label":
                    "surcharge_incidence",
            },
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="incomplete_quote_claim",
            rows=incomplete_rows,
            claimed={"complete_quote": True},
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="prediction_refused_small_n",
            rows=small_history_rows,
            next_quote=next_quote,
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="prediction_refused_basis_mismatch",
            rows=basis_rows,
            next_quote=NextQuote(
                lane="port_aurora_to_westhaven",
                carrier="Westhaven Carriers",
                mode="air", quote_total=1000.0,
                currency="USD",
                quote_date="2026-12-29"),
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="prediction_refused_no_provenance",
            rows=no_provenance_rows,
            next_quote=next_quote,
            provenance=None,
            synthetic=True),
        SurchargeHistory(
            name="calibrated_interval",
            rows=calibrated_rows,
            claimed={
                "predictable_within_pct": 0.10,
                "predictable_coverage": 0.90,
            },
            next_quote=next_quote,
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="masking_lane", rows=masking_rows,
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="selection_bias_disputed",
            rows=disputed_rows,
            provenance="disputed_only",
            synthetic=True),
        SurchargeHistory(
            name="inconsistent_totals",
            rows=inconsistent_rows,
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="small_n_wilson",
            rows=small_n_rows,
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="percentage_only",
            rows=percentage_rows,
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="average_of_percentages",
            rows=average_rows,
            claimed={"pooled_incidence": 0.50},
            provenance="all_shipments",
            synthetic=True),
        SurchargeHistory(
            name="currency_mixing",
            rows=currency_rows,
            provenance="all_shipments",
            synthetic=True),
    ]


def labeled_rows(date="2026-12-29"):
    """Labeled rows from actually running audits.

    One row per reference arm, carrying the
    verdict and the key measured numbers the
    receipt computed. Synthetic throughout.
    """
    rows = []
    for history in reference_runs():
        receipt = audit_surcharge_history(history)
        pooled = receipt.stats["pooled"]
        prediction = receipt.prediction
        rows.append({
            "module": "surcharge_receipt",
            "arm": history.name,
            "synthetic": True,
            "verdict": receipt.verdict,
            "measured_shipments": pooled["measured"],
            "hits": pooled["hits"],
            "surcharge_incidence":
                pooled["surcharge_incidence"],
            "incidence_wilson_95":
                pooled["incidence_wilson_95"],
            "unexpected_share_of_quote_spend":
                pooled["unexpected_share_of_quote_spend"],
            "unexpected_share_of_final_spend":
                pooled["unexpected_share_of_final_spend"],
            "mean_unexpected_pct_of_quote":
                pooled["mean_unexpected_pct_of_quote"],
            "median_unexpected_pct_of_quote":
                pooled["median_unexpected_pct_of_quote"],
            "p90_unexpected_pct_of_quote":
                pooled["p90_unexpected_pct_of_quote"],
            "pooled_uplift": pooled["pooled_uplift"],
            "quote_completeness_coverage":
                receipt.stats["completeness"][
                    "quote_completeness_coverage"],
            "provenance": history.provenance,
            "prediction_issued": (
                None if prediction is None
                else prediction["issued"]),
            "prediction_interval": (
                None if prediction is None
                else prediction["interval"]),
            "prediction_refusals": (
                [] if prediction is None
                else prediction["refusals"]),
            "coverage_backtest": (
                None if prediction is None
                else prediction["coverage_backtest"]),
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date,
        })
    return rows


__all__ = [
    "SurchargeLineItem", "QuotedSurcharge",
    "ShipmentRow", "NextQuote",
    "SurchargeHistory", "SurchargeReceiptRun",
    "SurchargeReceipt", "audit_surcharge_history",
    "audit_run", "predict_next_quote",
    "lane_breakdown", "carrier_breakdown",
    "compare_histories", "reference_runs",
    "labeled_rows", "wilson_interval", "quantile",
    "KNOWN_SURCHARGE_CLASSES", "RATE_DENOMINATORS",
    "HEADLINE_LABELS", "PRIOR_ART_REGISTRY",
    "MIN_HISTORY_FOR_PREDICTION",
    "MIN_SHIPMENTS_FOR_STABLE_INCIDENCE",
]
