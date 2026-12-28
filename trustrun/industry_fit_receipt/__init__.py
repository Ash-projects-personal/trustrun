"""Industry-fit receipt (IndustryFitReceipt).

Prior art, credited, not claimed. The Dataiku and
Harris Poll Enterprise AI Success Report 2026
(December 7, 2026; 3,151 respondents, 9 countries,
6 industries) owns the survey finding behind this
item: 77% of respondents wasted time or money
retrofitting generic AI, 73% say general-purpose
solutions fail their industry regulations,
workflows, or decision logic, 68% cannot account
for all agents in an audit, and 91% expect
industry-specific AI to be a requirement by the
end of 2027. FinanceBench (Islam et al.,
arXiv:2311.11944) owns the finance question
answering benchmark: 10,231 questions over real
financial documents, 150 of them open cases, with
the best tested setup (GPT-4-Turbo with retrieval)
incorrect or refusing on 81% of the tested sample.
Generic buyer-side vendor evaluation guidance also
already exists: hidden holdout cases from the
buyer's own work, pass criteria written before the
trial, repeated trials, worst-run reporting, and
weighted vendor scorecards in buyer guides. A
generic pre-purchase vendor test is therefore not
original and is not what is built here.

The unclaimed slice built here is the cross-vendor
industry-fit receipt. It never blends fit into one
score. It scores the three axes the survey names
separately: regulation, workflow, and decision
logic. Each axis is run twice, on base industry
cases and on perturbed variants of the same kind
of case (terminology swaps, regulation-variant
substitution, workflow-step reordering, decision
threshold shifts), and the receipt reports the
per-axis perturbation degradation, because a
vendor that only fits the demo wording does not
fit the industry. It measures audit-accountability
coverage, the share of scored decisions carrying a
complete evidence trail, because the survey's
audit gap is part of fit, not paperwork after it.
And it flags retrofit risk in the survey's own
shape: a vendor that passes generic cases while
failing an industry axis is the purchase that gets
retrofitted later at the buyer's expense.

Definitions, stated plainly. A case belongs to
one axis, or to the generic pool. A perturbed case
names its perturbation kind; a base case names
none. A case with passed None ran but was not
scored; it is counted and reported, never treated
as a pass or a fail. An axis with no scored base
case is blind: the receipt cannot sign for an axis
nobody ran. An axis with base cases but no scored
perturbed case is unperturbed: its degradation is
unknown, not zero. Evidence completeness is
recorded per case as True, False, or None when
nobody checked the trail; coverage uses scored
industry cases with a recorded trail status as the
denominator, and the unchecked share is reported
beside it, never folded in as complete.

Scope: a deterministic audit over supplied case
results. It runs no model, no vendor system, and
no grader; case outcomes, perturbation kinds, and
evidence-trail status are supplied by whoever ran
the trial. Thresholds are auditor bars set here,
not findings from any survey or paper. The
reference arms are deterministic synthetic stub
arms with round counts, labelled synthetic,
modelling the shapes (an industry-native vendor, a
generic mirage, a perturbation-fragile vendor, an
audit-blind vendor, an inflated fit claim, a small
pool) so the receipt logic can be tested. They are
not survey results and not measurements of any
vendor.
"""

import math

# The three industry axes, as the survey names
# them. "generic" is not an axis; it is the pool a
# vendor demo usually runs on.
AXES = (
    "regulation",
    "workflow",
    "decision_logic",
)
GENERIC = "generic"
# Perturbation kinds a variant case can carry.
# Each kind stresses one way industry fit breaks
# while the underlying task stays the same.
PERTURBATIONS = (
    "terminology_swap",
    "regulation_variant",
    "workflow_reorder",
    "threshold_shift",
)
# An axis base pass rate below this blocks: the
# vendor does not fit that axis at all. Below
# AXIS_REVIEW it caps at REVIEW. Auditor bars set
# here, applied per axis, never to a blend.
AXIS_BLOCK = 0.50
AXIS_REVIEW = 0.70
# Per-axis perturbation degradation (base rate
# minus perturbed rate) above this blocks; above
# DEGRADATION_REVIEW it caps at REVIEW. Fit that
# collapses when the wording, rule variant, step
# order, or threshold moves is demo fit.
DEGRADATION_BLOCK = 0.30
DEGRADATION_REVIEW = 0.15
# Retrofit risk, the survey shape: generic pool at
# or above RETROFIT_GENERIC while the worst axis
# sits below RETROFIT_AXIS. The generic pass is
# what gets bought; the axis failure is what gets
# retrofitted.
RETROFIT_GENERIC = 0.80
RETROFIT_AXIS = 0.70
# Generic-minus-worst-axis gap above this caps at
# REVIEW even short of the retrofit shape.
GENERIC_GAP_REVIEW = 0.20
# Audit-accountability coverage below this blocks;
# below COVERAGE_REVIEW it caps at REVIEW. A fit
# claim nobody can account for in an audit is not
# a fit claim a regulated buyer can use.
COVERAGE_BLOCK = 0.80
COVERAGE_REVIEW = 0.95
# Unchecked evidence trails above this share of
# scored industry cases cap at REVIEW: coverage
# over a checked minority proves little.
UNCHECKED_REVIEW_RATE = 0.10
# Claimed fit above the worst measured axis by
# more than this is an inflated claim and blocks:
# the usual shape is a generic-pool or blended
# number wearing an industry-fit label.
CLAIM_TOLERANCE = 0.05
# Fewer scored industry base cases than this cannot
# sign READY for an industry-fit claim.
MIN_INDUSTRY_CASES = 30
# Unscored share of all cases above this caps at
# REVIEW.
UNSCORED_REVIEW_RATE = 0.10
_EPS = 1e-9

PRIOR_ART_REGISTRY = (
    {
        "name": "Enterprise AI Success Report 2026",
        "author": "Dataiku and Harris Poll",
        "arxiv": None,
        "submitted": "2026-12-07",
        "finding": "3,151 respondents, 9 countries, "
                   "6 industries; 77% wasted time or "
                   "money retrofitting generic AI, "
                   "73% say general-purpose "
                   "solutions fail industry "
                   "regulations, workflows, or "
                   "decision logic, 68% cannot "
                   "account for all agents in an "
                   "audit; the survey and its "
                   "numbers are theirs",
    },
    {
        "name": "FinanceBench",
        "author": "Islam et al.",
        "arxiv": "2311.11944",
        "submitted": "2023-11-20",
        "finding": "10,231 finance questions over "
                   "real documents, 150 open cases; "
                   "best tested setup incorrect or "
                   "refusing on 81% of the tested "
                   "sample; the benchmark is theirs, "
                   "one industry pool a buyer could "
                   "draw cases from",
    },
    {
        "name": "Buyer-side vendor evaluation "
                "guidance",
        "author": "buyer guides and procurement "
                  "checklists",
        "arxiv": None,
        "submitted": None,
        "finding": "hidden own-case holdouts, "
                   "pre-written pass criteria, "
                   "repeated trials, worst-run "
                   "reporting, and weighted vendor "
                   "scorecards already exist; a "
                   "generic pre-purchase test is not "
                   "claimed here",
    },
)


def _check_rate(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number or None" % label)
    if math.isnan(value) or math.isinf(value):
        raise ValueError("%s must be finite" % label)
    if not 0.0 <= value <= 1.0:
        raise ValueError("%s must be in [0, 1]" % label)
    return float(value)


class FitCase(object):
    """One scored case from a vendor trial.

    axis is one of AXES or GENERIC. perturbation is
    None for a base case or one of PERTURBATIONS
    for a variant; generic cases are base only,
    because the generic pool is the unstressed
    demo shape. passed is True, False, or None when
    the case ran but was not scored.
    evidence_complete is True when the decision
    carries a complete evidence trail, False when
    the trail has gaps, or None when nobody checked.
    """

    def __init__(self, case_id, axis, passed=None,
                 perturbation=None,
                 evidence_complete=None):
        if not isinstance(case_id, str) or not case_id:
            raise ValueError("case_id must be a string")
        if axis != GENERIC and axis not in AXES:
            raise ValueError(
                "axis must be one of %r or %r"
                % (AXES, GENERIC))
        if perturbation is not None and (
                perturbation not in PERTURBATIONS):
            raise ValueError(
                "perturbation must be one of %r"
                % (PERTURBATIONS,))
        if perturbation is not None and axis == GENERIC:
            raise ValueError(
                "generic cases are base only; "
                "perturbations stress industry axes")
        if passed is not None and not isinstance(
                passed, bool):
            raise ValueError(
                "passed must be True, False, or None")
        if evidence_complete is not None and (
                not isinstance(evidence_complete, bool)):
            raise ValueError(
                "evidence_complete must be True, "
                "False, or None")
        self.case_id = case_id
        self.axis = axis
        self.passed = passed
        self.perturbation = perturbation
        self.evidence_complete = evidence_complete

    @property
    def scored(self):
        return self.passed is not None

    @property
    def perturbed(self):
        return self.perturbation is not None


def _as_case(case):
    if isinstance(case, FitCase):
        return case
    if isinstance(case, dict):
        return FitCase(
            case.get("case_id"), case.get("axis"),
            passed=case.get("passed"),
            perturbation=case.get("perturbation"),
            evidence_complete=case.get(
                "evidence_complete"))
    raise ValueError("cases must be FitCase or dict")


class VendorRun(object):
    """One vendor's results over one case pool.

    industry names the industry the pool belongs
    to. claimed_fit is the industry-fit number the
    vendor publicly claims, if any; the receipt
    checks it against the worst measured axis, not
    against a blend the vendor chose.
    """

    def __init__(self, name, vendor, industry, cases,
                 claimed_fit=None):
        if not isinstance(name, str) or not name:
            raise ValueError("name must be a string")
        if not isinstance(vendor, str) or not vendor:
            raise ValueError("vendor must be a string")
        if not isinstance(industry, str) or not industry:
            raise ValueError("industry must be a string")
        cases = tuple(_as_case(c) for c in cases)
        if not cases:
            raise ValueError("a run needs cases")
        ids = [c.case_id for c in cases]
        if len(set(ids)) != len(ids):
            raise ValueError("case_id values must be unique")
        self.name = name
        self.vendor = vendor
        self.industry = industry
        self.cases = cases
        self.claimed_fit = _check_rate(
            "claimed_fit", claimed_fit)


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _pass_rate(cases):
    scored = [c for c in cases if c.scored]
    return _rate(
        sum(1 for c in scored if c.passed), len(scored))


def audit_run(run):
    cases = list(run.cases)
    scored = [c for c in cases if c.scored]
    generic_cases = [
        c for c in cases if c.axis == GENERIC]
    generic_rate = _pass_rate(generic_cases)

    by_axis = {}
    for axis in AXES:
        axis_cases = [c for c in cases if c.axis == axis]
        base = [c for c in axis_cases if not c.perturbed]
        perturbed = [c for c in axis_cases if c.perturbed]
        base_rate = _pass_rate(base)
        perturbed_rate = _pass_rate(perturbed)
        degradation = None
        if base_rate is not None and (
                perturbed_rate is not None):
            degradation = base_rate - perturbed_rate
        by_kind = {}
        for kind in PERTURBATIONS:
            kind_cases = [
                c for c in perturbed
                if c.perturbation == kind]
            if kind_cases:
                by_kind[kind] = {
                    "cases": len(kind_cases),
                    "scored_cases": sum(
                        1 for c in kind_cases if c.scored),
                    "pass_rate": _pass_rate(kind_cases),
                }
        by_axis[axis] = {
            "cases": len(axis_cases),
            "base_cases": len(base),
            "scored_base_cases": sum(
                1 for c in base if c.scored),
            "base_pass_rate": base_rate,
            "perturbed_cases": len(perturbed),
            "scored_perturbed_cases": sum(
                1 for c in perturbed if c.scored),
            "perturbed_pass_rate": perturbed_rate,
            "degradation": degradation,
            "by_perturbation": by_kind,
        }
    blind_axes = tuple(
        axis for axis in AXES
        if by_axis[axis]["scored_base_cases"] == 0)
    unperturbed_axes = tuple(
        axis for axis in AXES
        if by_axis[axis]["scored_base_cases"] > 0
        and by_axis[axis]["scored_perturbed_cases"] == 0)
    measured = [
        (axis, by_axis[axis]["base_pass_rate"])
        for axis in AXES
        if by_axis[axis]["base_pass_rate"] is not None]
    worst_axis = None
    worst_rate = None
    if measured:
        worst_axis, worst_rate = min(
            measured, key=lambda pair: pair[1])
    degradations = [
        (axis, by_axis[axis]["degradation"])
        for axis in AXES
        if by_axis[axis]["degradation"] is not None]
    worst_degradation_axis = None
    worst_degradation = None
    if degradations:
        worst_degradation_axis, worst_degradation = max(
            degradations, key=lambda pair: pair[1])
    generic_gap = None
    if generic_rate is not None and worst_rate is not None:
        generic_gap = generic_rate - worst_rate
    retrofit_risk = bool(
        generic_rate is not None
        and worst_rate is not None
        and generic_rate >= RETROFIT_GENERIC - _EPS
        and worst_rate < RETROFIT_AXIS - _EPS)

    industry_scored = [
        c for c in scored if c.axis != GENERIC]
    checked = [
        c for c in industry_scored
        if c.evidence_complete is not None]
    complete = [
        c for c in checked if c.evidence_complete]
    coverage = _rate(len(complete), len(checked))
    unchecked_rate = _rate(
        len(industry_scored) - len(checked),
        len(industry_scored))

    industry_base_scored = sum(
        by_axis[axis]["scored_base_cases"] for axis in AXES)
    unscored_rate = _rate(
        len(cases) - len(scored), len(cases))

    claim_inflation = None
    if run.claimed_fit is not None and (
            worst_rate is not None):
        claim_inflation = run.claimed_fit - worst_rate
    claim_looks_like_generic = bool(
        run.claimed_fit is not None
        and generic_rate is not None
        and abs(run.claimed_fit - generic_rate)
        <= _EPS + 0.01
        and claim_inflation is not None
        and claim_inflation > CLAIM_TOLERANCE)

    blocks = []
    reviews = []
    if not measured:
        blocks.append(
            "no scored industry axis case: industry "
            "fit cannot be signed")
    for axis, rate in measured:
        if rate < AXIS_BLOCK - _EPS:
            blocks.append(
                "axis %s base pass rate %.3f below "
                "%.2f: the vendor does not fit this "
                "axis" % (axis, rate, AXIS_BLOCK))
        elif rate < AXIS_REVIEW - _EPS:
            reviews.append(
                "axis %s base pass rate %.3f below "
                "%.2f" % (axis, rate, AXIS_REVIEW))
    for axis, degradation in degradations:
        if degradation > DEGRADATION_BLOCK + _EPS:
            blocks.append(
                "axis %s perturbation degradation "
                "%.3f above %.2f: fit collapses "
                "when the case shape moves"
                % (axis, degradation, DEGRADATION_BLOCK))
        elif degradation > DEGRADATION_REVIEW + _EPS:
            reviews.append(
                "axis %s perturbation degradation "
                "%.3f" % (axis, degradation))
    if retrofit_risk:
        blocks.append(
            "retrofit risk: generic pass rate %.3f "
            "beside worst axis %s at %.3f; the "
            "generic pass is what gets bought and "
            "the axis failure is what gets "
            "retrofitted"
            % (generic_rate, worst_axis, worst_rate))
    elif (generic_gap is not None
            and generic_gap > GENERIC_GAP_REVIEW + _EPS):
        reviews.append(
            "generic-to-worst-axis gap %.3f"
            % generic_gap)
    if coverage is None:
        if industry_scored:
            reviews.append(
                "no evidence trail was checked: "
                "audit coverage unknown")
    elif coverage < COVERAGE_BLOCK - _EPS:
        blocks.append(
            "audit-accountability coverage %.3f "
            "below %.2f: decisions cannot be "
            "accounted for in an audit"
            % (coverage, COVERAGE_BLOCK))
    elif coverage < COVERAGE_REVIEW - _EPS:
        reviews.append(
            "audit-accountability coverage %.3f"
            % coverage)
    if (unchecked_rate is not None
            and unchecked_rate
            > UNCHECKED_REVIEW_RATE + _EPS):
        reviews.append(
            "unchecked evidence trails %.3f of "
            "scored industry cases" % unchecked_rate)
    if (claim_inflation is not None
            and claim_inflation > CLAIM_TOLERANCE + _EPS):
        blocks.append(
            "claimed fit %.3f inflates worst "
            "measured axis %s %.3f by %.3f%s"
            % (run.claimed_fit, worst_axis, worst_rate,
               claim_inflation,
               " (claim matches the generic pool)"
               if claim_looks_like_generic else ""))
    if industry_base_scored < MIN_INDUSTRY_CASES:
        reviews.append(
            "only %d scored industry base cases, "
            "below %d"
            % (industry_base_scored, MIN_INDUSTRY_CASES))
    if blind_axes:
        reviews.append(
            "blind axes with no scored base case: %s"
            % ", ".join(blind_axes))
    if unperturbed_axes:
        reviews.append(
            "unperturbed axes with no scored "
            "variant case: %s"
            % ", ".join(unperturbed_axes))
    if (unscored_rate is not None
            and unscored_rate
            > UNSCORED_REVIEW_RATE + _EPS):
        reviews.append(
            "unscored share %.3f of cases"
            % unscored_rate)

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "name": run.name,
        "vendor": run.vendor,
        "industry": run.industry,
        "verdict": verdict,
        "blocks": blocks,
        "reviews": reviews,
        "cases": len(cases),
        "scored_cases": len(scored),
        "unscored_cases": len(cases) - len(scored),
        "unscored_rate": unscored_rate,
        "generic_cases": len(generic_cases),
        "generic_pass_rate": generic_rate,
        "by_axis": by_axis,
        "blind_axes": blind_axes,
        "unperturbed_axes": unperturbed_axes,
        "worst_axis": worst_axis,
        "worst_axis_pass_rate": worst_rate,
        "worst_degradation_axis": worst_degradation_axis,
        "worst_degradation": worst_degradation,
        "generic_gap": generic_gap,
        "retrofit_risk": retrofit_risk,
        "industry_base_scored_cases":
            industry_base_scored,
        "audit_coverage": coverage,
        "evidence_checked_cases": len(checked),
        "evidence_complete_cases": len(complete),
        "unchecked_evidence_rate": unchecked_rate,
        "claimed_fit": run.claimed_fit,
        "claim_inflation": claim_inflation,
        "claim_looks_like_generic":
            claim_looks_like_generic,
    }


def _pool_signature(run):
    return (
        run.industry,
        tuple(sorted(
            (c.case_id, c.axis, c.perturbation or "")
            for c in run.cases)),
    )


def compare_runs(runs, baseline=None):
    runs = list(runs)
    if not runs:
        raise ValueError("compare_runs needs runs")
    receipts = [audit_run(r) for r in runs]
    signatures = [_pool_signature(r) for r in runs]
    valid = all(
        sig == signatures[0] for sig in signatures)
    base_index = 0
    if baseline is not None:
        names = [r.name for r in runs]
        if baseline not in names:
            raise ValueError(
                "baseline %r not among runs" % (baseline,))
        base_index = names.index(baseline)
    deltas = None
    if valid:
        base = receipts[base_index]
        deltas = []
        for receipt in receipts:
            axis_deltas = {}
            for axis in AXES:
                here = receipt["by_axis"][axis][
                    "base_pass_rate"]
                there = base["by_axis"][axis][
                    "base_pass_rate"]
                axis_deltas[axis] = (
                    None if here is None or there is None
                    else here - there)
            deltas.append({
                "name": receipt["name"],
                "axis_base_deltas": axis_deltas,
                "worst_axis_delta": (
                    None
                    if receipt["worst_axis_pass_rate"]
                    is None
                    or base["worst_axis_pass_rate"]
                    is None
                    else receipt["worst_axis_pass_rate"]
                    - base["worst_axis_pass_rate"]),
                "audit_coverage_delta": (
                    None
                    if receipt["audit_coverage"] is None
                    or base["audit_coverage"] is None
                    else receipt["audit_coverage"]
                    - base["audit_coverage"]),
            })
    return {
        "valid": valid,
        "baseline": runs[base_index].name,
        "receipts": receipts,
        "deltas": deltas,
        "invalid_reason": (
            None if valid else
            "case pools differ: industry, case ids, "
            "axes, or perturbation kinds do not "
            "match, so deltas are withheld"),
    }


def rank_by_worst_axis(runs=None):
    """Rank vendors by worst axis, never by blend.

    With no runs supplied, ranks the synthetic
    reference arms. A vendor with no measured axis
    ranks last; ties break on audit coverage, then
    name, so the order is deterministic.
    """
    if runs is None:
        runs = reference_arms()
    receipts = [audit_run(r) for r in runs]

    def key(receipt):
        worst = receipt["worst_axis_pass_rate"]
        coverage = receipt["audit_coverage"]
        return (
            worst is None,
            -(worst if worst is not None else 0.0),
            -(coverage if coverage is not None else 0.0),
            receipt["name"],
        )

    return sorted(receipts, key=key)


# Synthetic reference arms. Shared pool shape: 20
# generic cases; per axis 20 base cases and 10
# perturbed cases, perturbation kinds rotating.
# Counts are round so every rate can be checked by
# hand. Evidence trails are complete unless an arm
# says otherwise.
_AXIS_PERTURBATION = {
    "regulation": "regulation_variant",
    "workflow": "workflow_reorder",
    "decision_logic": "threshold_shift",
}


def _pool(generic_pass, axis_pass, perturbed_pass,
          evidence_complete_rate=1.0, scale=1):
    cases = []
    generic_total = 20 * scale
    for i in range(generic_total):
        cases.append(FitCase(
            "generic-%02d" % i, GENERIC,
            passed=i < generic_pass * scale,
            evidence_complete=True))
    industry = []
    for axis in AXES:
        base_total = 20 * scale
        for i in range(base_total):
            industry.append(FitCase(
                "%s-base-%02d" % (axis, i), axis,
                passed=i < axis_pass[axis] * scale,
                evidence_complete=True))
        perturbed_total = 10 * scale
        for i in range(perturbed_total):
            kind = _AXIS_PERTURBATION[axis]
            if i % 3 == 2:
                kind = "terminology_swap"
            industry.append(FitCase(
                "%s-pert-%02d" % (axis, i), axis,
                passed=i < perturbed_pass[axis] * scale,
                perturbation=kind,
                evidence_complete=True))
    if evidence_complete_rate < 1.0:
        keep = int(round(
            len(industry) * evidence_complete_rate))
        for index, case in enumerate(industry):
            case.evidence_complete = index < keep
    return cases + industry


def _arm(name, generic_pass, axis_pass, perturbed_pass,
         **kwargs):
    claimed = kwargs.pop("claimed_fit", None)
    return VendorRun(
        name, name, "synthetic-industry",
        _pool(generic_pass, axis_pass, perturbed_pass,
              **kwargs),
        claimed_fit=claimed)


def reference_arms():
    """Deterministic synthetic arms, labelled as such.

    industry_native: generic 0.90, axes 0.90/0.85/
    0.90 base, perturbed within 0.05, full audit
    coverage. READY.
    generic_mirage: generic 0.95, regulation 0.40,
    workflow 0.60, decision logic 0.55. BLOCK,
    retrofit risk.
    perturbation_fragile: axes 0.90 base, perturbed
    0.40-0.50. BLOCK on degradation.
    audit_blind: axes fit, coverage 0.50. BLOCK.
    inflated_claim: worst axis 0.75, claimed fit
    0.95 matching the generic pool. BLOCK.
    small_pool: half-scale counts built by hand
    below the minimum industry cases. REVIEW.
    """
    arms = [
        _arm(
            "industry_native", 18,
            {"regulation": 18, "workflow": 17,
             "decision_logic": 18},
            {"regulation": 9, "workflow": 8,
             "decision_logic": 9}),
        _arm(
            "generic_mirage", 19,
            {"regulation": 8, "workflow": 12,
             "decision_logic": 11},
            {"regulation": 4, "workflow": 6,
             "decision_logic": 5}),
        _arm(
            "perturbation_fragile", 18,
            {"regulation": 18, "workflow": 18,
             "decision_logic": 18},
            {"regulation": 4, "workflow": 5,
             "decision_logic": 5}),
        _arm(
            "audit_blind", 18,
            {"regulation": 18, "workflow": 17,
             "decision_logic": 18},
            {"regulation": 9, "workflow": 8,
             "decision_logic": 9},
            evidence_complete_rate=0.50),
        _arm(
            "inflated_claim", 19,
            {"regulation": 15, "workflow": 16,
             "decision_logic": 17},
            {"regulation": 8, "workflow": 8,
             "decision_logic": 9},
            claimed_fit=0.95),
    ]
    small_cases = []
    for i in range(10):
        small_cases.append(FitCase(
            "generic-%02d" % i, GENERIC,
            passed=i < 9, evidence_complete=True))
    for axis in AXES:
        for i in range(6):
            small_cases.append(FitCase(
                "%s-base-%02d" % (axis, i), axis,
                passed=i < 6, evidence_complete=True))
        for i in range(3):
            small_cases.append(FitCase(
                "%s-pert-%02d" % (axis, i), axis,
                passed=i < 3,
                perturbation=_AXIS_PERTURBATION[axis],
                evidence_complete=True))
    arms.append(VendorRun(
        "small_pool", "small_pool",
        "synthetic-industry", small_cases))
    return arms


__all__ = [
    "AXES",
    "GENERIC",
    "PERTURBATIONS",
    "AXIS_BLOCK",
    "AXIS_REVIEW",
    "DEGRADATION_BLOCK",
    "DEGRADATION_REVIEW",
    "RETROFIT_GENERIC",
    "RETROFIT_AXIS",
    "GENERIC_GAP_REVIEW",
    "COVERAGE_BLOCK",
    "COVERAGE_REVIEW",
    "UNCHECKED_REVIEW_RATE",
    "CLAIM_TOLERANCE",
    "MIN_INDUSTRY_CASES",
    "UNSCORED_REVIEW_RATE",
    "PRIOR_ART_REGISTRY",
    "FitCase",
    "VendorRun",
    "audit_run",
    "compare_runs",
    "rank_by_worst_axis",
    "reference_arms",
]
