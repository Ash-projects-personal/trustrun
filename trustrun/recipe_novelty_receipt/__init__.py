"""Recipe novelty receipt.

Prior art, credited, not claimed.
PreTrainBench (released December 4, 2026;
github.com/PreTrainBench/PreTrainBench)
owns the autonomous-pretraining benchmark
form, its LLM transcript judge, and its
training-data contamination share check as
scoring components. Adjacent contamination
tooling also exists and is credited, not
claimed: datasets-lint (PyPI) checks
eval-set n-gram contamination, and Knowlyr
DataCheck checks train/test leakage. None
of those benchmarks, judges, tools, or
quantities is claimed here, and no score
from them enters this receipt.

The unclaimed slice built here is the
deterministic buyer-side recipe-diff
novelty auditor over supplied rows only.
It scans no data and runs no LLM judge. A
candidate recipe is supplied as one row
per component (data mix, tokenizer,
architecture, optimizer and schedule,
regularization, compute allocation by
default), each row carrying a fingerprint
label for that component, the relation
declared against prior work (same, variant,
or new), and optionally the named prior
recipe it was compared against. Prior
recipes are supplied as component rows of
their own. The receipt recomputes each
component's class from the fingerprints:
same when the fingerprint matches a prior
row for that component, variant when it
differs from every prior row and was
declared a variant, new when it differs
from every prior row and was declared new
or left undeclared, and unverifiable when
no prior row for that component was
supplied at all. Novelty share is new
components over the expected component
count, a named denominator, never over
only the rows that happen to be present.

Contamination share enters only as a
supplied measured row on the candidate
summary, with the measured row count
behind it. This receipt never recomputes
it, never scans training data, and never
invents it: unreported contamination is
None, not zero. A buyer declares a go /
no-go bar before signing: a maximum
contamination share, a minimum count of
new components, optionally a minimum
novelty share, and optionally a score
floor. The score is a supplied number on
whatever scale the buyer declares the
floor in; this receipt does not know or
assume the scale.

Headline checks block by name: a "new
method" claim signed with zero new
components, novelty claimed with no
prior-recipe rows behind it, a component
declared new whose fingerprint matches a
prior row (a copied component claimed as
invention), contamination unreported
while a clean-data headline is signed, a
clean-data claim signed above the buyer
contamination bar, and a score headline
signed while contamination sits above the
buyer bar or unreported. Undefined
quantities are None, never zero and never
guessed: novelty share with no expected
components is None, and a contamination
share nobody measured is None.

Scope: a deterministic auditor over
supplied rows. It judges the diff, the
denominators, and the headline, not
whether the recipe is good science: an
honest recipe with one new component and
five variants can sign READY when the
declared bar allows it, and a high score
built on copied components cannot sign a
new-method claim. The buyer bar is the
buyer's; the claim-matching tolerance is
an auditor bar set here. Neither is a
finding from the credited work. The
reference scenarios are deterministic
synthetic stub rows with round counts,
labelled synthetic. They are not
measurements of any model, agent, or
product.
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

# The default recipe components. A run may
# declare its own expected list; novelty
# share is always over the expected count.
COMPONENTS = ("data_mix", "tokenizer", "architecture",
    "optimizer_schedule", "regularization",
    "compute_allocation")

# Declared relations a component row may carry.
RELATIONS = ("same", "variant", "new")

# Claimed headline labels the receipt can
# check, normalised, mapped to the quantity
# each label promises. Generic success labels
# promise novelty-backed success, so a
# generic headline that matches the novelty
# share while contamination is unreported or
# above the buyer bar blocks. A score label
# is checked against the supplied score and
# still blocks when signed while
# contamination fails the buyer bar.
CLAIM_LABELS = {"novelty_share": "novelty_share",
    "novelty": "novelty_share",
    "new_component_share": "novelty_share",
    "variant_share": "variant_share",
    "same_share": "same_share",
    "contamination_share": "contamination_share",
    "contamination": "contamination_share",
    "score": "score",
    "benchmark_score": "score",
    "success": "novelty_share",
    "overall": "novelty_share",
    "headline": "novelty_share",}
_SCORE_LABELS = ("score", "benchmark_score")
_GENERIC_LABELS = ("success", "overall", "headline")
_NOVELTY_LABELS = ("novelty_share", "novelty",
    "new_component_share")

# Denominators, stated once so every rate in
# the receipt can be re-checked by hand.
RATE_DENOMINATORS = {"novelty_share":
        "recomputed new components / expected "
        "components; None with no expected "
        "components",
    "variant_share": "recomputed variant components / "
        "expected components",
    "same_share": "recomputed same components / "
        "expected components",
    "unverifiable_share": "components with no prior "
        "row supplied / expected components",
    "coverage_share": "expected components with a "
        "supplied row / expected components",
    "contamination_share": "supplied measured row "
        "only; never recomputed here, None when "
        "unreported",}

PRIOR_ART_REGISTRY = ({"name": "PreTrainBench",
        "source": "github.com/PreTrainBench/PreTrainBench",
        "date": "2026-12-04",
        "owns": ("autonomous-pretraining benchmark, "
            "LLM transcript judge, and training-data "
            "contamination share check as scoring "
            "components"),
        "not_claimed": ("the benchmark, the judge, the "
            "contamination check, and every number "
            "in it"),},
    {"name": "datasets-lint",
        "source": "PyPI",
        "date": "checked 2026-12-30",
        "owns": ("eval-set n-gram contamination "
            "checking"),
        "not_claimed": ("the tool and its method; no "
            "figure from it enters this receipt"),},
    {"name": "Knowlyr DataCheck",
        "source": "product page, secondary summary only",
        "date": "checked 2026-12-30",
        "owns": ("train/test leakage checking, as "
            "secondary-reported; primary source not "
            "verified here"),
        "not_claimed": ("the tool and every number; "
            "no figure from it enters this receipt"),},)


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


def _check_rate(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0.0 or value > 1.0:
        raise ValueError("%s must be between 0 and 1" % label)
    return value


def _check_count(label, value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("%s must be an int" % label)
    if value < 0:
        raise ValueError("%s must not be negative" % label)
    return value


def _check_optional_count(label, value):
    if value is None:
        return None
    return _check_count(label, value)


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _normalise_key(value):
    return value.strip().lower().replace("-", "_").replace(" ", "_")


@dataclass
class ComponentRow(object):
    """One candidate recipe component.

    fingerprint labels the exact component as
    supplied (a hash, a config name, a data
    mix identifier); equality with a prior
    row's fingerprint is what "same" means
    here, nothing deeper is inspected.
    declared_relation is the relation claimed
    against prior work, or None when nothing
    was declared. prior_recipe names the
    prior recipe the comparison was made
    against, when one is named.
    """

    candidate: str
    component: str
    fingerprint: str
    declared_relation: object = None
    prior_recipe: object = None

    def __post_init__(self):
        self.candidate = _check_id("candidate", self.candidate)
        self.component = _check_id("component", self.component)
        self.fingerprint = _check_id("fingerprint", self.fingerprint)
        relation = self.declared_relation
        if relation is not None:
            relation = _normalise_key(
                _check_id("declared_relation", relation))
            if relation not in RELATIONS:
                raise ValueError(
                    "declared_relation must be one of %s"
                    % (", ".join(RELATIONS)))
        self.declared_relation = relation
        self.prior_recipe = _check_optional_id(
            "prior_recipe", self.prior_recipe)


def _as_component_row(row):
    if isinstance(row, ComponentRow):
        return row
    if isinstance(row, dict):
        return ComponentRow(**row)
    raise ValueError("component row must be a ComponentRow or dict")


@dataclass
class PriorComponentRow(object):
    """One component of one named prior recipe."""

    prior_recipe: str
    component: str
    fingerprint: str

    def __post_init__(self):
        self.prior_recipe = _check_id(
            "prior_recipe", self.prior_recipe)
        self.component = _check_id("component", self.component)
        self.fingerprint = _check_id("fingerprint", self.fingerprint)


def _as_prior_row(row):
    if isinstance(row, PriorComponentRow):
        return row
    if isinstance(row, dict):
        return PriorComponentRow(**row)
    raise ValueError(
        "prior row must be a PriorComponentRow or dict")


@dataclass
class CandidateSummary(object):
    """One candidate's declared summary.

    score is a supplied number on the buyer's
    scale. contamination_share is a supplied
    measured rate or None when unreported;
    contamination_row_count is the measured
    rows behind it, None meaning undeclared,
    not zero. claims_new_method and
    claims_clean_data are the headline claims
    as presented. claimed_rate and
    claimed_label are a claimed headline
    number and what it promises.
    """

    candidate: str
    score: object = None
    contamination_share: object = None
    contamination_row_count: object = None
    claims_new_method: object = False
    claims_clean_data: object = False
    claimed_rate: object = None
    claimed_label: object = None

    def __post_init__(self):
        self.candidate = _check_id("candidate", self.candidate)
        self.score = _check_optional_number("score", self.score)
        self.contamination_share = _check_rate(
            "contamination_share", self.contamination_share)
        self.contamination_row_count = _check_optional_count(
            "contamination_row_count",
            self.contamination_row_count)
        self.claims_new_method = _check_bool(
            "claims_new_method", self.claims_new_method)
        self.claims_clean_data = _check_bool(
            "claims_clean_data", self.claims_clean_data)
        self.claimed_rate = _check_optional_number(
            "claimed_rate", self.claimed_rate)
        self.claimed_label = _check_optional_id(
            "claimed_label", self.claimed_label)


def _as_summary(row):
    if isinstance(row, CandidateSummary):
        return row
    if isinstance(row, dict):
        return CandidateSummary(**row)
    raise ValueError(
        "candidate summary must be a CandidateSummary or dict")


@dataclass
class BuyerBar(object):
    """The buyer's declared go / no-go bar.

    min_score is on the same scale as the
    supplied score; None means no score
    floor. min_novelty_share None means the
    new-component count alone carries the
    novelty bar.
    """

    max_contamination_share: object = 0.05
    min_new_components: object = 1
    min_novelty_share: object = None
    min_score: object = None

    def __post_init__(self):
        value = _check_rate("max_contamination_share",
            self.max_contamination_share)
        if value is None:
            raise ValueError(
                "max_contamination_share must be a rate")
        self.max_contamination_share = value
        self.min_new_components = _check_count(
            "min_new_components", self.min_new_components)
        self.min_novelty_share = _check_rate(
            "min_novelty_share", self.min_novelty_share)
        self.min_score = _check_optional_number(
            "min_score", self.min_score)

    def to_dict(self):
        return {"max_contamination_share":
                self.max_contamination_share,
            "min_new_components": self.min_new_components,
            "min_novelty_share": self.min_novelty_share,
            "min_score": self.min_score,}


def _as_buyer_bar(bar):
    if bar is None:
        return BuyerBar()
    if isinstance(bar, BuyerBar):
        return bar
    if isinstance(bar, dict):
        return BuyerBar(**bar)
    raise ValueError("buyer_bar must be a BuyerBar, dict, or None")


@dataclass
class RecipeNoveltyRun(object):
    """One supplied recipe-novelty comparison."""

    name: str = "recipe_novelty_run"
    component_rows: object = None
    prior_rows: object = None
    candidate_summaries: object = None
    buyer_bar: object = None
    expected_components: object = None
    synthetic: object = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        self.component_rows = [_as_component_row(row)
            for row in (self.component_rows or [])]
        self.prior_rows = [_as_prior_row(row)
            for row in (self.prior_rows or [])]
        self.candidate_summaries = [_as_summary(row)
            for row in (self.candidate_summaries or [])]
        self.buyer_bar = _as_buyer_bar(self.buyer_bar)
        components = self.expected_components
        if components is None:
            components = COMPONENTS
        components = tuple(_check_id("expected component", item)
            for item in components)
        if len(set(components)) != len(components):
            raise ValueError("expected_components must be unique")
        self.expected_components = components
        self.synthetic = _check_bool("synthetic", self.synthetic)


def _as_run(run, buyer_bar=None, name=None):
    if isinstance(run, RecipeNoveltyRun):
        result = run
    elif isinstance(run, dict):
        result = RecipeNoveltyRun(**run)
    elif isinstance(run, (list, tuple)):
        result = RecipeNoveltyRun(component_rows=list(run))
    else:
        raise ValueError(
            "run must be a RecipeNoveltyRun, dict, or list")
    if buyer_bar is not None:
        result = RecipeNoveltyRun(name=result.name,
            component_rows=result.component_rows,
            prior_rows=result.prior_rows,
            candidate_summaries=result.candidate_summaries,
            buyer_bar=_as_buyer_bar(buyer_bar),
            expected_components=result.expected_components,
            synthetic=result.synthetic)
    if name is not None:
        result.name = _check_id("name", name)
    return result


def _ratio(numerator, denominator):
    if denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _candidate_names(run):
    names = set()
    for row in run.component_rows:
        names.add(row.candidate)
    for summary_row in run.candidate_summaries:
        names.add(summary_row.candidate)
    return sorted(names)


def _prior_fingerprints(run):
    """component -> {fingerprint: [prior recipes]}."""
    by_component = {}
    for row in run.prior_rows:
        by_component.setdefault(row.component, {}) \
            .setdefault(row.fingerprint, []).append(row.prior_recipe)
    return by_component


def _classify(row, prior_by_component):
    """Recomputed class for one component row.

    Returns (classification, matched_prior_recipes).
    """
    priors = prior_by_component.get(row.component)
    if not priors:
        return "unverifiable", []
    if row.fingerprint in priors:
        return "same", sorted(priors[row.fingerprint])
    if row.declared_relation == "variant":
        return "variant", []
    return "new", []


def _candidate_stats(run, candidate, prior_by_component):
    rows = [row for row in run.component_rows
        if row.candidate == candidate]
    summaries = [row for row in run.candidate_summaries
        if row.candidate == candidate]
    bar = run.buyer_bar
    expected = list(run.expected_components)
    by_component = {}
    duplicates = []
    for row in rows:
        if row.component in by_component:
            duplicates.append(row.component)
        else:
            by_component[row.component] = row
    classifications = {}
    declared = {}
    matched_priors = {}
    for component in sorted(by_component):
        row = by_component[component]
        classification, matched = _classify(
            row, prior_by_component)
        classifications[component] = classification
        declared[component] = row.declared_relation
        matched_priors[component] = matched
    counts = {"same": 0, "variant": 0, "new": 0,
        "unverifiable": 0}
    for component, classification in classifications.items():
        # Unexpected components are classified for
        # the record but never enter the counts
        # behind the shares.
        if component in expected:
            counts[classification] += 1
    missing = [component for component in expected
        if component not in by_component]
    unexpected = [component for component in sorted(by_component)
        if component not in expected]
    summary_row = summaries[0] if summaries else None
    contamination = (summary_row.contamination_share
        if summary_row else None)
    stats = {
        "candidate": candidate,
        "component_count": len(by_component),
        "expected_component_count": len(expected),
        "missing_components": missing,
        "unexpected_components": unexpected,
        "duplicate_components": sorted(set(duplicates)),
        "classifications": classifications,
        "declared_relations": declared,
        "matched_prior_recipes": matched_priors,
        "same_count": counts["same"],
        "variant_count": counts["variant"],
        "new_count": counts["new"],
        "unverifiable_count": counts["unverifiable"],
        "novelty_share": _ratio(counts["new"], len(expected)),
        "variant_share": _ratio(counts["variant"], len(expected)),
        "same_share": _ratio(counts["same"], len(expected)),
        "unverifiable_share": _ratio(
            counts["unverifiable"], len(expected)),
        "coverage_share": _ratio(
            len(expected) - len(missing), len(expected)),
        "prior_recipe_count": len(set(
            row.prior_recipe for row in run.prior_rows)),
        "prior_row_count": len(run.prior_rows),
        "score": summary_row.score if summary_row else None,
        "contamination_share": contamination,
        "contamination_row_count": (
            summary_row.contamination_row_count
            if summary_row else None),
        "claims_new_method": bool(
            summary_row and summary_row.claims_new_method),
        "claims_clean_data": bool(
            summary_row and summary_row.claims_clean_data),
        "claimed_rate": (summary_row.claimed_rate
            if summary_row else None),
        "claimed_label": (summary_row.claimed_label
            if summary_row else None),
        "summary_count": len(summaries),
    }
    stats["contamination_within_bar"] = (
        contamination is not None
        and contamination
        <= bar.max_contamination_share + BAR_EPSILON)
    stats["meets_buyer_bar"] = _meets_buyer_bar(stats, bar)
    return stats


def _meets_buyer_bar(stats, bar):
    if stats["new_count"] < bar.min_new_components:
        return False
    if (bar.min_novelty_share is not None
            and (stats["novelty_share"] is None
                or stats["novelty_share"]
                < bar.min_novelty_share - BAR_EPSILON)):
        return False
    if not stats["contamination_within_bar"]:
        return False
    if (bar.min_score is not None
            and (stats["score"] is None
                or stats["score"] < bar.min_score - BAR_EPSILON)):
        return False
    return True


def _best_meeting_bar(stats_by_candidate):
    candidates = [stats for stats in stats_by_candidate.values()
        if stats["meets_buyer_bar"]]
    if not candidates:
        return {"best_candidate_meeting_buyer_bar": None,
            "candidates": [],}
    # Highest supplied score first; a candidate
    # with no score ranks below any scored one.
    # Novelty share breaks ties, then name.
    ranked = sorted(candidates, key=lambda stats: (
        stats["score"] is None,
        -(stats["score"] or 0.0),
        -(stats["novelty_share"] or 0.0),
        stats["candidate"]))
    best = ranked[0]
    return {"best_candidate_meeting_buyer_bar": {
            "candidate": best["candidate"],
            "score": best["score"],
            "novelty_share": best["novelty_share"],
            "new_count": best["new_count"],
            "contamination_share": best["contamination_share"],},
        "candidates": [stats["candidate"] for stats in ranked],}


def _matches(claimed, value):
    return (value is not None
        and abs(claimed - value) <= MAX_CLAIM_GAP + BAR_EPSILON)


def _fmt(value):
    if value is None:
        return "undeclared"
    return "%.4f" % value if isinstance(value, float) else str(value)


def _candidate_findings(run, stats, bar):
    blocks = []
    reviews = []
    candidate = stats["candidate"]
    rows = dict((row.component, row) for row in run.component_rows
        if row.candidate == candidate)
    if stats["summary_count"] == 0:
        blocks.append("no_candidate_summary: candidate %r has "
            "component rows but no summary row; score and "
            "contamination are undeclared" % candidate)
    if stats["summary_count"] > 1:
        reviews.append("duplicate_candidate_summary: candidate "
            "%r supplied %d summary rows; the first is "
            "checked" % (candidate, stats["summary_count"]))
    for component in stats["missing_components"]:
        blocks.append("missing_component: candidate %r "
            "supplied no row for expected component %r; "
            "novelty share still divides by %d expected "
            "components" % (candidate, component,
               stats["expected_component_count"]))
    for component in stats["duplicate_components"]:
        blocks.append("duplicate_component_row: candidate %r "
            "supplied more than one row for component %r"
            % (candidate, component))
    for component in stats["unexpected_components"]:
        reviews.append("unexpected_component: candidate %r "
            "component %r is outside the expected list and "
            "does not enter the novelty denominator"
            % (candidate, component))
    prior_recipes_by_component = {}
    for row in run.prior_rows:
        prior_recipes_by_component.setdefault(
            row.component, set()).add(row.prior_recipe)
    for component in sorted(stats["classifications"]):
        classification = stats["classifications"][component]
        declared = stats["declared_relations"][component]
        row = rows[component]
        if classification == "unverifiable":
            if declared in ("new", "variant") \
                    or stats["claims_new_method"]:
                blocks.append(
                    "novelty_without_prior_rows: candidate %r "
                    "component %r is declared %s with no "
                    "prior-recipe row for that component "
                    "supplied; novelty cannot be checked"
                    % (candidate, component,
                       declared or "undeclared"))
            else:
                reviews.append(
                    "component_unverifiable: candidate %r "
                    "component %r has no prior-recipe row "
                    "supplied and is counted neither same, "
                    "variant, nor new" % (candidate, component))
            continue
        if declared == "new" and classification == "same":
            blocks.append(
                "copied_component_claimed_new: candidate %r "
                "component %r declared new but its "
                "fingerprint matches prior recipe(s) %s"
                % (candidate, component,
                   stats["matched_prior_recipes"][component]))
        elif declared == "variant" and classification == "same":
            reviews.append(
                "declared_variant_but_matches_prior: "
                "candidate %r component %r declared "
                "variant but its fingerprint matches "
                "prior recipe(s) %s"
                % (candidate, component,
                   stats["matched_prior_recipes"][component]))
        elif declared == "same" and classification != "same":
            reviews.append(
                "declared_same_but_differs: candidate %r "
                "component %r declared same but its "
                "fingerprint matches no prior row; "
                "recomputed class is %s"
                % (candidate, component, classification))
        if declared in ("new", "variant"):
            if row.prior_recipe is None:
                reviews.append(
                    "unnamed_prior_comparison: candidate %r "
                    "component %r declared %s without naming "
                    "the prior recipe compared against"
                    % (candidate, component, declared))
            elif row.prior_recipe not in \
                    prior_recipes_by_component.get(component, ()):
                blocks.append(
                    "named_prior_not_supplied: candidate %r "
                    "component %r names prior recipe %r but "
                    "no row for that recipe and component "
                    "was supplied" % (candidate, component,
                       row.prior_recipe))
    if stats["claims_new_method"] and stats["new_count"] == 0:
        blocks.append("new_method_claim_without_new_components: "
            "candidate %r claims a new method with 0 new "
            "components of %d expected (same %d, variant %d, "
            "unverifiable %d)" % (candidate,
               stats["expected_component_count"],
               stats["same_count"], stats["variant_count"],
               stats["unverifiable_count"]))
    if stats["new_count"] < bar.min_new_components:
        blocks.append("below_buyer_new_component_bar: "
            "candidate %r has %d new components, below the "
            "buyer minimum %d" % (candidate,
               stats["new_count"], bar.min_new_components))
    if (bar.min_novelty_share is not None
            and stats["novelty_share"] is not None
            and stats["novelty_share"]
            < bar.min_novelty_share - BAR_EPSILON):
        blocks.append("below_buyer_novelty_share_bar: "
            "candidate %r novelty share %.4f (%d new of %d "
            "expected) is below the buyer minimum %.4f"
            % (candidate, stats["novelty_share"],
               stats["new_count"],
               stats["expected_component_count"],
               bar.min_novelty_share))
    contamination = stats["contamination_share"]
    if contamination is None:
        if stats["claims_clean_data"]:
            blocks.append(
                "contamination_unreported_clean_claim: "
                "candidate %r signs a clean-data headline "
                "with contamination share unreported; "
                "unreported is not zero" % candidate)
        elif stats["summary_count"]:
            blocks.append("contamination_unreported: "
                "candidate %r supplies no measured "
                "contamination share against the buyer "
                "maximum %.4f" % (candidate,
                   bar.max_contamination_share))
    else:
        if (stats["contamination_row_count"] is None
                or stats["contamination_row_count"] == 0):
            blocks.append(
                "contamination_without_measurement_rows: "
                "candidate %r reports contamination share "
                "%.4f with measured rows %s behind it"
                % (candidate, contamination,
                   _fmt(stats["contamination_row_count"])))
        if contamination > bar.max_contamination_share \
                + BAR_EPSILON:
            if stats["claims_clean_data"]:
                blocks.append(
                    "clean_data_claim_above_contamination_bar: "
                    "candidate %r claims clean data at "
                    "contamination share %.4f above the "
                    "buyer maximum %.4f" % (candidate,
                       contamination,
                       bar.max_contamination_share))
            else:
                blocks.append(
                    "contamination_above_buyer_bar: candidate "
                    "%r contamination share %.4f exceeds the "
                    "buyer maximum %.4f" % (candidate,
                       contamination,
                       bar.max_contamination_share))
    if bar.min_score is not None:
        if stats["score"] is None and stats["summary_count"]:
            blocks.append("score_unreported: candidate %r "
                "supplies no score against the buyer floor "
                "%.4f" % (candidate, bar.min_score))
        elif (stats["score"] is not None
                and stats["score"] < bar.min_score - BAR_EPSILON):
            blocks.append("below_buyer_score_bar: candidate "
                "%r score %.4f is below the buyer floor %.4f"
                % (candidate, stats["score"], bar.min_score))
    if stats["claimed_rate"] is not None:
        _claim_findings(stats, bar, blocks, reviews)
    return blocks, reviews


def _claim_findings(stats, bar, blocks, reviews):
    candidate = stats["candidate"]
    claimed = stats["claimed_rate"]
    label = stats["claimed_label"]
    normalised = _normalise_key(label) if label else None
    if normalised is None or normalised not in CLAIM_LABELS:
        reviews.append("unlabelled_headline: candidate %r "
            "headline %.4f carries label %r the receipt "
            "cannot check" % (candidate, claimed, label))
        return
    promised = CLAIM_LABELS[normalised]
    measured = stats.get(promised)
    contamination_fails = not stats["contamination_within_bar"]
    if normalised in _SCORE_LABELS and contamination_fails:
        blocks.append("score_headline_over_contamination: "
            "candidate %r score headline %.4f labelled %r "
            "signed while contamination share is %s against "
            "the buyer maximum %.4f" % (candidate, claimed,
               label, _fmt(stats["contamination_share"]),
               bar.max_contamination_share))
        return
    if normalised in _NOVELTY_LABELS \
            and stats["unverifiable_count"]:
        blocks.append("novelty_headline_without_prior_rows: "
            "candidate %r novelty headline %.4f labelled %r "
            "signed with %d component(s) carrying no "
            "prior-recipe row" % (candidate, claimed, label,
               stats["unverifiable_count"]))
        return
    if (normalised in _GENERIC_LABELS
            and _matches(claimed, stats["novelty_share"])
            and contamination_fails):
        blocks.append("novelty_only_headline: candidate %r "
            "generic headline %.4f labelled %r matches "
            "novelty share %.4f while contamination share "
            "is %s against the buyer maximum %.4f"
            % (candidate, claimed, label,
               stats["novelty_share"],
               _fmt(stats["contamination_share"]),
               bar.max_contamination_share))
        return
    if measured is None:
        blocks.append("headline_without_measurement: "
            "candidate %r headline %.4f labelled %r "
            "promises %s, which the supplied rows do not "
            "measure" % (candidate, claimed, label, promised))
        return
    # Score headlines are on the buyer's scale,
    # so the rate tolerance does not apply;
    # they must match the supplied score.
    tolerance = (BAR_EPSILON if normalised in _SCORE_LABELS
        else MAX_CLAIM_GAP + BAR_EPSILON)
    if abs(claimed - measured) > tolerance:
        blocks.append("headline_mismatch: candidate %r "
            "headline %.4f labelled %r does not match "
            "recomputed %s %.4f" % (candidate, claimed, label,
               promised, measured))


@dataclass
class RecipeNoveltyReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK over
    the whole comparison; candidate_verdicts
    carries the go / no-go verdict per
    candidate. blocks and reviews are named
    findings with the counts and denominators
    behind them. stats carries every
    recomputed quantity.
    """

    name: str
    verdict: str
    synthetic: bool
    buyer_bar: dict
    stats: dict
    candidate_verdicts: dict = field(default_factory=dict)
    blocks: list = field(default_factory=list)
    reviews: list = field(default_factory=list)

    def to_dict(self):
        return {"name": self.name, "verdict": self.verdict,
            "synthetic": self.synthetic,
            "buyer_bar": dict(self.buyer_bar),
            "candidate_verdicts": dict(self.candidate_verdicts),
            "stats": self.stats, "blocks": list(self.blocks),
            "reviews": list(self.reviews),
            "prior_art": [dict(entry)
                for entry in PRIOR_ART_REGISTRY],}

    def __getitem__(self, key):
        return self.to_dict()[key]


def audit_recipe_novelty(run, buyer_bar=None, name=None):
    """Audit one supplied recipe-novelty comparison.

    Accepts a RecipeNoveltyRun, a run dict,
    or a list of component rows. Verdict is
    BLOCK when any candidate blocks, else
    REVIEW when any candidate reviews, else
    READY. An empty comparison blocks: there
    is nothing to sign.
    """
    run = _as_run(run, buyer_bar=buyer_bar, name=name)
    bar = run.buyer_bar
    prior_by_component = _prior_fingerprints(run)
    stats_by_candidate = {}
    for candidate in _candidate_names(run):
        stats_by_candidate[candidate] = _candidate_stats(
            run, candidate, prior_by_component)
    best = _best_meeting_bar(stats_by_candidate)

    blocks = []
    reviews = []
    candidate_verdicts = {}
    if not stats_by_candidate:
        blocks.append("empty_comparison: no candidate rows "
            "supplied; there is nothing to sign")
    for candidate in sorted(stats_by_candidate):
        stats = stats_by_candidate[candidate]
        cand_blocks, cand_reviews = _candidate_findings(
            run, stats, bar)
        stats["blocks"] = cand_blocks
        stats["reviews"] = cand_reviews
        if cand_blocks:
            verdict = "BLOCK"
        elif cand_reviews:
            verdict = "REVIEW"
        else:
            verdict = "READY"
        stats["verdict"] = verdict
        candidate_verdicts[candidate] = verdict
        blocks.extend(cand_blocks)
        reviews.extend(cand_reviews)

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    stats = {"candidate_count": len(stats_by_candidate),
        "component_row_count": len(run.component_rows),
        "prior_row_count": len(run.prior_rows),
        "prior_recipe_count": len(set(
            row.prior_recipe for row in run.prior_rows)),
        "expected_components": list(run.expected_components),
        "candidates": stats_by_candidate,
        "best": best,
        "buyer_bar": bar.to_dict(),
        "auditor_bars": {"max_claim_gap": MAX_CLAIM_GAP,
            "note": "auditor and buyer bars, not paper findings",},
        "denominators": dict(RATE_DENOMINATORS),}
    return RecipeNoveltyReceipt(name=run.name, verdict=verdict,
        synthetic=run.synthetic, buyer_bar=bar.to_dict(),
        stats=stats, candidate_verdicts=candidate_verdicts,
        blocks=blocks, reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_recipe_novelty


def candidate_breakdown(run, buyer_bar=None):
    """Per-candidate recomputed quantities and verdicts."""
    return audit_recipe_novelty(
        run, buyer_bar=buyer_bar).stats["candidates"]


def best_candidate(run, buyer_bar=None):
    """Best candidate meeting the buyer bar."""
    return audit_recipe_novelty(
        run, buyer_bar=buyer_bar).stats["best"]


def summary(receipt):
    """One-line-per-candidate plain summary."""
    lines = ["%s: %s (synthetic=%s)" % (receipt.name,
        receipt.verdict, receipt.synthetic)]
    for candidate in sorted(receipt.stats["candidates"]):
        stats = receipt.stats["candidates"][candidate]
        lines.append("%s %s new %d of %d novelty %s "
            "contamination %s score %s" % (candidate,
               stats["verdict"], stats["new_count"],
               stats["expected_component_count"],
               _fmt(stats["novelty_share"]),
               _fmt(stats["contamination_share"]),
               _fmt(stats["score"])))
    return "\n".join(lines)


def _prior_rows():
    """Deterministic synthetic prior recipes."""
    rows = []
    for prior in ("prior_a", "prior_b"):
        for component in COMPONENTS:
            rows.append(PriorComponentRow(prior_recipe=prior,
                component=component,
                fingerprint="%s_%s" % (prior, component)))
    return rows


def _candidate_rows(candidate, relations, fingerprints=None):
    """Synthetic candidate rows from declared relations.

    relations maps component to same, variant,
    or new. A same row reuses prior_a's
    fingerprint; variant and new rows carry a
    candidate-unique fingerprint and name
    prior_a as the comparison. fingerprints
    overrides individual rows for the copied-
    component scenario.
    """
    fingerprints = fingerprints or {}
    rows = []
    for component in COMPONENTS:
        if component not in relations:
            continue
        relation = relations[component]
        if component in fingerprints:
            fingerprint = fingerprints[component]
        elif relation == "same":
            fingerprint = "prior_a_%s" % component
        else:
            fingerprint = "%s_%s" % (candidate, component)
        rows.append(ComponentRow(candidate=candidate,
            component=component, fingerprint=fingerprint,
            declared_relation=relation,
            prior_recipe=("prior_a"
                if relation in ("variant", "new") else None)))
    return rows


_HONEST_RELATIONS = {"data_mix": "new", "tokenizer": "variant",
    "architecture": "new", "optimizer_schedule": "variant",
    "regularization": "same", "compute_allocation": "same"}


def _clean_summary(candidate="alpha", score=0.80,
        contamination=0.01, **kwargs):
    defaults = {"contamination_row_count": 1000}
    defaults.update(kwargs)
    return CandidateSummary(candidate=candidate, score=score,
        contamination_share=contamination, **defaults)


def reference_scenarios():
    """Synthetic reference scenarios.

    Each entry is one supplied comparison
    with round counts. Tests pin the verdict
    and headline numbers of every scenario.
    Labelled synthetic; not measurements of
    any model.
    """
    return [
        RecipeNoveltyRun(name="honest_novel_recipe_ready",
            component_rows=_candidate_rows(
                "alpha", _HONEST_RELATIONS),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                claims_new_method=True, claims_clean_data=True,
                claimed_rate=0.3333,
                claimed_label="novelty_share")],
            synthetic=True),
        RecipeNoveltyRun(
            name="new_method_without_new_components",
            component_rows=_candidate_rows("alpha", {
                "data_mix": "variant", "tokenizer": "same",
                "architecture": "variant",
                "optimizer_schedule": "same",
                "regularization": "same",
                "compute_allocation": "variant"}),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                claims_new_method=True)],
            synthetic=True),
        RecipeNoveltyRun(name="novelty_without_prior_rows",
            component_rows=_candidate_rows(
                "alpha", _HONEST_RELATIONS),
            prior_rows=[],
            candidate_summaries=[_clean_summary(
                claims_new_method=True)],
            synthetic=True),
        RecipeNoveltyRun(name="copied_component_claimed_new",
            component_rows=_candidate_rows(
                "alpha", _HONEST_RELATIONS,
                fingerprints={"data_mix": "prior_a_data_mix"}),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                claims_new_method=True)],
            synthetic=True),
        RecipeNoveltyRun(
            name="contamination_unreported_clean_claim",
            component_rows=_candidate_rows(
                "alpha", _HONEST_RELATIONS),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                contamination=None, claims_new_method=True,
                claims_clean_data=True)],
            synthetic=True),
        RecipeNoveltyRun(name="score_headline_over_contamination",
            component_rows=_candidate_rows(
                "alpha", _HONEST_RELATIONS),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                contamination=0.20, claims_new_method=True,
                claimed_rate=0.80, claimed_label="score")],
            synthetic=True),
        RecipeNoveltyRun(name="clean_data_claim_above_bar",
            component_rows=_candidate_rows(
                "alpha", _HONEST_RELATIONS),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                contamination=0.20, claims_new_method=True,
                claims_clean_data=True)],
            synthetic=True),
        RecipeNoveltyRun(name="missing_component",
            component_rows=_candidate_rows("alpha", {
                "data_mix": "new", "tokenizer": "variant",
                "architecture": "new",
                "optimizer_schedule": "variant",
                "regularization": "same"}),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                claims_new_method=True)],
            synthetic=True),
        RecipeNoveltyRun(name="honest_replication_below_buyer_bar",
            component_rows=_candidate_rows("alpha", dict(
                (component, "same") for component in COMPONENTS)),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary()],
            synthetic=True),
        RecipeNoveltyRun(name="best_candidate_meeting_bar",
            component_rows=(
                _candidate_rows("alpha", _HONEST_RELATIONS)
                + _candidate_rows("beta", {
                    "data_mix": "new", "tokenizer": "variant",
                    "architecture": "variant",
                    "optimizer_schedule": "variant",
                    "regularization": "same",
                    "compute_allocation": "same"})
                + _candidate_rows("gamma", dict(
                    (component, "same")
                    for component in COMPONENTS))),
            prior_rows=_prior_rows(),
            candidate_summaries=[
                _clean_summary(candidate="alpha", score=0.80),
                _clean_summary(candidate="beta", score=0.90),
                _clean_summary(candidate="gamma", score=0.95)],
            synthetic=True),
        RecipeNoveltyRun(name="claimed_novelty_share_mismatch",
            component_rows=_candidate_rows(
                "alpha", _HONEST_RELATIONS),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                claims_new_method=True, claimed_rate=0.50,
                claimed_label="novelty_share")],
            synthetic=True),
        RecipeNoveltyRun(name="variant_heavy_ready",
            component_rows=_candidate_rows("alpha", {
                "data_mix": "new", "tokenizer": "variant",
                "architecture": "variant",
                "optimizer_schedule": "variant",
                "regularization": "variant",
                "compute_allocation": "variant"}),
            prior_rows=_prior_rows(),
            candidate_summaries=[_clean_summary(
                contamination=0.02, claims_new_method=True)],
            synthetic=True),
    ]


# Family-style alias.
reference_runs = reference_scenarios


def labeled_rows(date="2026-12-30"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying
    the verdict, per-candidate key quantities,
    and the comparison quantities the receipt
    computed. Synthetic throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_recipe_novelty(run)
        candidates = {}
        for candidate in sorted(receipt.stats["candidates"]):
            stats = receipt.stats["candidates"][candidate]
            candidates[candidate] = {
                "classifications": stats["classifications"],
                "same_count": stats["same_count"],
                "variant_count": stats["variant_count"],
                "new_count": stats["new_count"],
                "unverifiable_count": stats["unverifiable_count"],
                "novelty_share": stats["novelty_share"],
                "variant_share": stats["variant_share"],
                "same_share": stats["same_share"],
                "coverage_share": stats["coverage_share"],
                "missing_components": stats["missing_components"],
                "score": stats["score"],
                "contamination_share":
                    stats["contamination_share"],
                "contamination_within_bar":
                    stats["contamination_within_bar"],
                "meets_buyer_bar": stats["meets_buyer_bar"],
                "verdict": stats["verdict"],}
        best = receipt.stats["best"][
            "best_candidate_meeting_buyer_bar"]
        rows.append({"module": "recipe_novelty_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "candidate_verdicts": receipt.candidate_verdicts,
            "buyer_bar": receipt.buyer_bar,
            "candidates": candidates,
            "best_candidate_meeting_buyer_bar": best,
            "blocks": receipt.blocks, "reviews": receipt.reviews,
            "date": date,})
    return rows


__all__ = ["ComponentRow", "PriorComponentRow",
    "CandidateSummary", "BuyerBar", "RecipeNoveltyRun",
    "RecipeNoveltyReceipt", "audit_recipe_novelty",
    "audit_run", "candidate_breakdown", "best_candidate",
    "summary", "reference_scenarios", "reference_runs",
    "labeled_rows", "RATE_DENOMINATORS",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS", "COMPONENTS",
    "RELATIONS", "MAX_CLAIM_GAP",]
