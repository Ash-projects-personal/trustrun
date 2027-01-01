"""Top-ten reliability receipt.

Prior art, credited, not claimed.
Hardy et al., "Benchmarks as Measurement
Instruments" (arXiv:2612.12308, Dec 8, 2026)
owns the measurement theory: generalizability
theory applied to benchmarks, the relative G
coefficient for ranking decisions versus the
absolute Phi coefficient for score-level
decisions, 127 benchmarks studied, 108 with
enough models for a top-ten comparison, and
only 44% of those reaching G >= 0.9 among the
top ten even when full-field reliability
looks strong. Their tooling lives at
github.com/hardy-education/benchmark_reliability.
evalint owns KR-20 and Cronbach alpha
reliability with a smallest real difference.
fragompul/agentaudit owns confidence
intervals, ranking uncertainty, and Holm
corrected pairwise comparisons. The
leaderboard-resolution project owns
adjacent-pair separability and rank confidence
intervals. None of that work, its benchmarks,
or its numbers is claimed here, and no figure
from it enters the math. Two landmarks are
credited where they anchor an auditor bar
below: the 0.9 reliability level and the
twenty-model field the credited study needed
before a top-ten comparison was meaningful.

The unclaimed slice built here is the open,
deterministic, practitioner claim-support
receipt over supplied rows only. One case
supplies one benchmark's model rows (id, a
score as a fraction between 0 and 1, and an
optional standard error), the supplied
reliability coefficients for the top-ten
population (g_top_ten for relative ranking
decisions, phi_top_ten for absolute score
decisions, and optionally g_full_field so a
strong full-field number cannot mask a weak
top-ten one), and any headline claims. The
receipt never estimates G or Phi itself;
estimating them from item-level data is the
credited tooling's job, and the coefficients
arrive as supplied inputs. What the receipt
recomputes from the rows is the ranked order,
the top-ten set, the leader and its margin
over the runner-up, the top-ten spread, the
cutoff gap between tenth and eleventh,
adjacent gaps inside the top ten, pairwise
distinguishability where both standard errors
were supplied, which models cannot be told
apart from the leader, and whether the
headline claims survive those numbers and the
supplied coefficients.

Counting bases, stated once. Models rank by
supplied score, highest first; exact ties
break by model id so the order is
deterministic, and a tie is a zero gap, never
a lead. The top-ten set is the first ten
ranked models, or every supplied model when
fewer than ten were supplied, which is named
a short field. A supplied field of ten to
nineteen models is named a thin field: the
credited study needed at least twenty models
before including a benchmark in its top-ten
analysis, so a thinner supplied field reviews
by name; that anchor sets the review, and no
other credited figure enters the math. Two
models are distinguishable only when both
standard errors were supplied and the score
difference strictly exceeds 1.96 times the
square root of the sum of squared standard
errors; 1.96 is an auditor bar set here, not
a finding from the credited work. When either
standard error is missing the pair is
unmeasured, never guessed distinguishable and
never guessed tied. The adjacent
distinguishable share is distinguishable
adjacent top-ten pairs over all adjacent
top-ten pairs, and it is None when any needed
standard error is missing, because a partial
share would dress the unmeasured pairs as
measured. Duplicate model ids are rejected,
because per-row accounting needs unique rows.

Headline checks block by name, and
independent reasons stack, so one claim can
carry several named blocks: a leader, best,
or number-one claim signed for a model that
is not ranked first, while the leader cannot
be told apart from the runner-up, while that
distinguishability is unmeasured, or while
g_top_ten is missing or below the bar; a
beats claim signed while the named winner is
not ahead in the supplied scores, while the
pair is indistinguishable or unmeasured, or
while g_top_ten is missing or below the bar;
a reliable ranking or top-ten order claim
signed while any adjacent top-ten pair is
indistinguishable or unmeasured, while fewer
than two models were supplied, or while
g_top_ten is missing or below the bar; an
absolute score claim signed while phi_top_ten
is missing or below the bar, or while the
claimed score differs from the supplied score
by more than half a point on the 0-to-1
scale; and a claimed leader margin that
differs from the recomputed margin by more
than that tolerance, or that is claimed when
no margin was measured. A claim naming a
model id that was not supplied blocks by
name rather than raising, because the claim
was presented and the receipt judges it; a
structurally malformed claim, such as a model
claimed to beat itself, raises instead.
Generic headline labels (success, overall,
headline) promise the leader score, and a
generic headline signed over an unsupported
leader blocks even when the number matches
the recomputed leader score. A leader is
unsupported when there is no runner-up, when
the leader is indistinguishable from the
runner-up or that check is unmeasured, or
when g_top_ten is missing or below the bar.
An unrecognised claim label blocks, and a
claimed quantity the rows do not measure
blocks. A short or thin field, missing or
below-bar coefficients, a full-field G that
clears the bar while the top-ten G does not,
unmeasured or indistinguishable adjacent
pairs, models indistinguishable from the
leader, a cutoff gap that cannot separate
tenth from eleventh so top-ten membership
itself is shaky, an empty model list, and a
missing headline review by name. Undefined
quantities are None, never zero and never
guessed: the leader margin, spread, and
shares on too few models, the cutoff gap
without an eleventh model, the adjacent
distinguishable share when standard errors
are incomplete, and the full-field masking
flag when either coefficient is missing.

Scope: a deterministic auditor over supplied
rows. It judges the accounting and the
headline, not whether the benchmark measures
anything worth measuring, whether a supplied
coefficient was estimated well, or whether a
score was earned. The 0.9 reliability bar,
the 1.96 distinguishability multiplier, and
the half-point claim tolerance are auditor
bars set here, not findings from the credited
work. The reference scenarios are
deterministic synthetic stub cases with round
numbers, labelled synthetic. They are not
measurements of any model, agent, or
benchmark.
"""

import math
from dataclasses import dataclass, field

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited work. Scores, coefficients,
# and rates are fractions between 0 and 1.
# The reliability bar follows the 0.9 landmark
# the credited study reports against.
RELIABILITY_BAR = 0.9
# Two scores are distinguishable when their
# difference strictly exceeds this multiplier
# times the combined standard error.
DISTINGUISHABILITY_Z = 1.96
# A claimed score, margin, or rate may differ
# from the recomputed one by rounding, not
# substance: half a point on the 0-to-1 scale.
MAX_CLAIM_GAP = 0.005
# Bar comparisons allow float dust.
BAR_EPSILON = 1e-9
# The ranked set the receipt audits.
TOP_TEN_SIZE = 10
# A supplied field below this size reviews as
# thin when it is not already short, following
# the credited study's inclusion anchor.
THIN_FIELD_MIN_MODELS = 20

# Claimed headline labels the receipt can
# check, normalised, mapped to the quantity
# each label promises. Generic success labels
# promise the leader score, so a generic
# headline over an unsupported leader blocks.
CLAIM_LABELS = {
    "leader_score": "leader_score",
    "leader_margin": "leader_margin",
    "margin": "leader_margin",
    "top_ten_spread": "top_ten_spread",
    "spread": "top_ten_spread",
    "cutoff_gap": "cutoff_gap",
    "adjacent_distinguishable_share":
        "adjacent_distinguishable_share",
    "distinguishable_share":
        "adjacent_distinguishable_share",
    "g_top_ten": "g_top_ten",
    "g": "g_top_ten",
    "phi_top_ten": "phi_top_ten",
    "phi": "phi_top_ten",
    "success": "leader_score",
    "overall": "leader_score",
    "headline": "leader_score",}
_GENERIC_LABELS = ("success", "overall", "headline")

# Counting bases, stated once so every
# quantity in the receipt can be re-checked
# by hand.
QUANTITY_BASES = {
    "leader_margin":
        "leader score minus runner-up score; None "
        "when fewer than two models were supplied",
    "top_ten_spread":
        "leader score minus the last model in the "
        "top-ten set; None when fewer than two "
        "models were supplied",
    "cutoff_gap":
        "tenth-ranked score minus eleventh-ranked "
        "score; None when no eleventh model was "
        "supplied",
    "adjacent_distinguishable_share":
        "distinguishable adjacent top-ten pairs / "
        "all adjacent top-ten pairs; None when "
        "there is no adjacent pair or any needed "
        "standard error is missing",
    "distinguishable":
        "both standard errors supplied and the "
        "score difference strictly exceeds 1.96 "
        "times the square root of the sum of "
        "squared standard errors; None when "
        "either standard error is missing",
    "g_top_ten_meets_bar":
        "supplied g_top_ten at or above the 0.9 "
        "auditor bar; None when g_top_ten was not "
        "supplied; the receipt never estimates G",
    "phi_top_ten_meets_bar":
        "supplied phi_top_ten at or above the 0.9 "
        "auditor bar; None when phi_top_ten was "
        "not supplied; the receipt never "
        "estimates Phi",
    "full_field_masks_top_ten":
        "supplied g_full_field at or above the bar "
        "while supplied g_top_ten is below it; "
        "None when either coefficient is missing",}

PRIOR_ART_REGISTRY = (
    {"name": "Hardy et al.",
        "source": "arXiv:2612.12308, Benchmarks as "
            "Measurement Instruments",
        "date": "2026-12-08",
        "owns": ("generalizability theory for "
            "benchmarks: relative G versus absolute "
            "Phi, 127 benchmarks, 108 with enough "
            "models for top-ten comparisons, only "
            "44% reaching G >= 0.9 among the top "
            "ten; tooling at github.com/"
            "hardy-education/benchmark_reliability"),
        "not_claimed": ("the theory, the study, its "
            "tooling, and every number in it; this "
            "receipt never estimates G or Phi and "
            "no figure from it enters the math "
            "beyond the credited 0.9 and "
            "twenty-model anchors"),},
    {"name": "evalint",
        "source": "evalint",
        "date": None,
        "owns": ("KR-20 and Cronbach alpha "
            "reliability with a smallest real "
            "difference"),
        "not_claimed": ("internal-consistency "
            "reliability estimation; no figure from "
            "it enters this receipt"),},
    {"name": "fragompul/agentaudit",
        "source": "github.com/fragompul/agentaudit",
        "date": None,
        "owns": ("confidence intervals, ranking "
            "uncertainty, and Holm corrected "
            "pairwise comparisons"),
        "not_claimed": ("interval estimation and "
            "multiple-comparison correction; no "
            "figure from it enters this receipt"),},
    {"name": "leaderboard-resolution",
        "source": "leaderboard-resolution project",
        "date": None,
        "owns": ("adjacent-pair separability and "
            "rank confidence intervals"),
        "not_claimed": ("separability and rank "
            "interval estimation; no figure from it "
            "enters this receipt"),},)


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


def _check_fraction(label, value):
    value = _check_number(label, value)
    if not 0 <= value <= 1:
        raise ValueError("%s must be between 0 and 1" % label)
    return value


def _check_optional_fraction(label, value):
    if value is None:
        return None
    return _check_fraction(label, value)


@dataclass
class ModelRow(object):
    """One supplied model row.

    score is the model's supplied benchmark
    score as a fraction between 0 and 1.
    standard_error is the optional supplied
    standard error of that score on the same
    scale; without it, pairwise
    distinguishability involving this model is
    unmeasured, never guessed.
    """

    model_id: object
    score: object
    standard_error: object = None

    def __post_init__(self):
        self.model_id = _check_id("model_id", self.model_id)
        self.score = _check_fraction("score", self.score)
        error = _check_optional_number(
            "standard_error", self.standard_error)
        if error is not None and error < 0:
            raise ValueError(
                "standard_error must not be negative")
        self.standard_error = error


# Short aliases accepted in supplied dicts,
# renamed to the canonical field. Supplying
# both an alias and its canonical field is
# an error, never a silent pick.
_MODEL_ALIASES = {
    "id": "model_id",
    "se": "standard_error",
    "stderr": "standard_error",}
_SUMMARY_ALIASES = {
    "leader": "claims_leader",
    "best": "claims_leader",
    "beats": "claims_beats",
    "reliable_ranking": "claims_reliable_ranking",
    "absolute_score": "claims_absolute_score",
    "leader_margin": "claimed_leader_margin",
    "claimed_margin": "claimed_leader_margin",
    "rate": "claimed_rate",
    "label": "claimed_label",}
_RUN_ALIASES = {
    "benchmark_id": "benchmark",
    "g": "g_top_ten",
    "phi": "phi_top_ten",
    "g_full": "g_full_field",}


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


def _as_model(row):
    if isinstance(row, ModelRow):
        return row
    if isinstance(row, dict):
        try:
            return ModelRow(
                **_apply_aliases(row, _MODEL_ALIASES))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError("model row must be a ModelRow or dict")


def _check_beats(value):
    """Normalise beats claims to [winner, loser] pairs.

    Accepts one pair, a list of pairs, or dicts
    naming winner and loser. A model claimed to
    beat itself is malformed and raises; naming
    an unsupplied model is judged by the audit,
    not here.
    """
    if value is None:
        return []
    if isinstance(value, dict):
        value = [value]
    elif (isinstance(value, (list, tuple)) and len(value) == 2
            and all(isinstance(item, str) for item in value)):
        value = [value]
    if not isinstance(value, (list, tuple)):
        raise ValueError(
            "claims_beats must be a pair or a list of pairs")
    pairs = []
    for pair in value:
        if isinstance(pair, dict):
            pair = _apply_aliases(pair, {
                "winner_id": "winner", "loser_id": "loser"})
            if set(pair) != set(["winner", "loser"]):
                raise ValueError(
                    "beats claim dict must name winner "
                    "and loser")
            winner = pair["winner"]
            loser = pair["loser"]
        elif isinstance(pair, (list, tuple)) and len(pair) == 2:
            winner, loser = pair
        else:
            raise ValueError(
                "each beats claim must be a "
                "[winner, loser] pair")
        winner = _check_id("beats winner", winner)
        loser = _check_id("beats loser", loser)
        if winner == loser:
            raise ValueError(
                "a model cannot be claimed to beat itself")
        pairs.append([winner, loser])
    return pairs


def _check_absolute(value):
    """Normalise absolute score claims.

    Accepts one [model_id, claimed_score] pair,
    a list of pairs, or dicts naming model_id
    and score. The claimed score is a fraction
    between 0 and 1 on the supplied scale.
    """
    if value is None:
        return []
    if isinstance(value, dict):
        value = [value]
    elif (isinstance(value, (list, tuple)) and len(value) == 2
            and isinstance(value[0], str)
            and isinstance(value[1], (int, float))
            and not isinstance(value[1], bool)):
        value = [value]
    if not isinstance(value, (list, tuple)):
        raise ValueError(
            "claims_absolute_score must be a pair or "
            "a list of pairs")
    claims = []
    for claim in value:
        if isinstance(claim, dict):
            claim = _apply_aliases(claim, {
                "id": "model_id",
                "claimed_score": "score"})
            if set(claim) != set(["model_id", "score"]):
                raise ValueError(
                    "absolute score claim dict must name "
                    "model_id and score")
            model_id = claim["model_id"]
            score = claim["score"]
        elif isinstance(claim, (list, tuple)) and len(claim) == 2:
            model_id, score = claim
        else:
            raise ValueError(
                "each absolute score claim must be a "
                "[model_id, claimed_score] pair")
        claims.append([
            _check_id("absolute claim model_id", model_id),
            _check_fraction("claimed absolute score", score)])
    return claims


@dataclass
class SummaryRow(object):
    """The headline claims as presented.

    claims_leader names the model claimed to be
    the leader, best, or number one, or None.
    claims_beats lists [winner, loser] pairs
    claimed to be ahead. claims_reliable_ranking
    claims the top-ten order is reliable.
    claims_absolute_score lists [model_id,
    claimed_score] pairs claimed as the model's
    score level. claimed_leader_margin is a
    claimed leader margin, a fraction between 0
    and 1. claimed_rate is a claimed headline
    number and claimed_label says what it
    promises; with no label supplied the field
    name itself promises the leader score.
    """

    claims_leader: object = None
    claims_beats: object = None
    claims_reliable_ranking: object = False
    claims_absolute_score: object = None
    claimed_leader_margin: object = None
    claimed_rate: object = None
    claimed_label: object = None

    def __post_init__(self):
        self.claims_leader = _check_optional_id(
            "claims_leader", self.claims_leader)
        self.claims_beats = _check_beats(self.claims_beats)
        self.claims_reliable_ranking = _check_bool(
            "claims_reliable_ranking",
            self.claims_reliable_ranking)
        self.claims_absolute_score = _check_absolute(
            self.claims_absolute_score)
        self.claimed_leader_margin = _check_optional_fraction(
            "claimed_leader_margin",
            self.claimed_leader_margin)
        self.claimed_rate = _check_optional_fraction(
            "claimed_rate", self.claimed_rate)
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
class TopTenReliabilityRun(object):
    """One supplied top-ten reliability case.

    benchmark names the benchmark the rows came
    from. models is the list of ModelRow (or
    dict) rows; an empty list is a valid empty
    case, though the receipt will not sign
    READY on it. g_top_ten and phi_top_ten are
    the supplied top-ten reliability
    coefficients, each a fraction between 0 and
    1 or None when not supplied; g_full_field
    is the optional supplied full-field G.
    summary may be one SummaryRow, a list of
    them, or None when no headline was
    presented.
    """

    name: str = "top_ten_reliability_run"
    benchmark: str = "benchmark"
    models: object = None
    g_top_ten: object = None
    phi_top_ten: object = None
    g_full_field: object = None
    summary: object = None
    synthetic: object = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        self.benchmark = _check_id("benchmark", self.benchmark)
        if self.models is None:
            raise ValueError("models must be supplied")
        if not isinstance(self.models, (list, tuple)):
            raise ValueError("models must be a list of rows")
        models = [_as_model(row) for row in self.models]
        seen = set()
        for row in models:
            if row.model_id in seen:
                raise ValueError(
                    "duplicate model id %r" % row.model_id)
            seen.add(row.model_id)
        self.models = models
        self.g_top_ten = _check_optional_fraction(
            "g_top_ten", self.g_top_ten)
        self.phi_top_ten = _check_optional_fraction(
            "phi_top_ten", self.phi_top_ten)
        self.g_full_field = _check_optional_fraction(
            "g_full_field", self.g_full_field)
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


_SUMMARY_KEYS = (
    "claims_leader", "claims_beats",
    "claims_reliable_ranking", "claims_absolute_score",
    "claimed_leader_margin", "claimed_rate",
    "claimed_label")


def _run_from_dict(row):
    row = dict(row)
    # Flat supplied summary values split out;
    # mixing flat and nested forms for the
    # summary is an error.
    flat_summary = {}
    for key in list(row):
        if key in _SUMMARY_KEYS or key in _SUMMARY_ALIASES:
            flat_summary[key] = row.pop(key)
    if flat_summary:
        if "summary" in row:
            raise ValueError(
                "supply summary nested or flat, not both")
        row["summary"] = flat_summary
    row = _apply_aliases(row, _RUN_ALIASES)
    try:
        return TopTenReliabilityRun(**row)
    except TypeError as error:
        raise ValueError(str(error))


def _as_run(run, name=None):
    if isinstance(run, TopTenReliabilityRun):
        result = run
    elif isinstance(run, dict):
        result = _run_from_dict(run)
    elif isinstance(run, (list, tuple)):
        # A bare list of model rows: no supplied
        # coefficients, no headline presented.
        result = TopTenReliabilityRun(models=list(run))
    else:
        raise ValueError(
            "run must be a TopTenReliabilityRun, dict, "
            "or a list of model rows")
    if name is not None:
        result = TopTenReliabilityRun(name=name,
            benchmark=result.benchmark,
            models=result.models,
            g_top_ten=result.g_top_ten,
            phi_top_ten=result.phi_top_ten,
            g_full_field=result.g_full_field,
            summary=result.summary_rows,
            synthetic=result.synthetic)
    return result


def _ratio(numerator, denominator):
    if denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _meets_bar(value):
    if value is None:
        return None
    return value >= RELIABILITY_BAR - BAR_EPSILON


def _distinguishable(first, second):
    """True, False, or None when unmeasured.

    Unmeasured means either standard error was
    not supplied; it is never read as tied and
    never as separated.
    """
    if (first.standard_error is None
            or second.standard_error is None):
        return None
    threshold = DISTINGUISHABILITY_Z * math.sqrt(
        first.standard_error ** 2
        + second.standard_error ** 2)
    return abs(first.score - second.score) \
        > threshold + BAR_EPSILON


def _case_stats(run):
    ranked = sorted(run.models,
        key=lambda row: (-row.score, row.model_id))
    total = len(ranked)
    top = ranked[:TOP_TEN_SIZE]
    leader = ranked[0] if ranked else None
    runner_up = ranked[1] if total >= 2 else None
    tenth = ranked[TOP_TEN_SIZE - 1] \
        if total >= TOP_TEN_SIZE else None
    eleventh = ranked[TOP_TEN_SIZE] \
        if total > TOP_TEN_SIZE else None
    adjacent = []
    for higher, lower in zip(top, top[1:]):
        adjacent.append({
            "higher_id": higher.model_id,
            "lower_id": lower.model_id,
            "gap": higher.score - lower.score,
            "distinguishable":
                _distinguishable(higher, lower),})
    adjacent_distinguishable = [pair for pair in adjacent
        if pair["distinguishable"] is True]
    adjacent_indistinguishable = [pair for pair in adjacent
        if pair["distinguishable"] is False]
    adjacent_unmeasured = [pair for pair in adjacent
        if pair["distinguishable"] is None]
    if adjacent and not adjacent_unmeasured:
        adjacent_share = _ratio(
            len(adjacent_distinguishable), len(adjacent))
    else:
        adjacent_share = None
    indistinguishable_from_leader = []
    if leader is not None:
        for row in top[1:]:
            if _distinguishable(leader, row) is False:
                indistinguishable_from_leader.append(
                    row.model_id)
    if run.g_top_ten is None or run.g_full_field is None:
        masks = None
        g_drop = None
    else:
        masks = bool(_meets_bar(run.g_full_field)
            and not _meets_bar(run.g_top_ten))
        g_drop = run.g_full_field - run.g_top_ten
    stats = {
        "benchmark": run.benchmark,
        "total_models": total,
        "ranked_model_ids":
            [row.model_id for row in ranked],
        "top_ten_count": len(top),
        "top_ten_model_ids":
            [row.model_id for row in top],
        "short_field": 0 < total < TOP_TEN_SIZE,
        "thin_field":
            TOP_TEN_SIZE <= total < THIN_FIELD_MIN_MODELS,
        "leader_id":
            leader.model_id if leader is not None else None,
        "leader_score":
            leader.score if leader is not None else None,
        "runner_up_id": (runner_up.model_id
            if runner_up is not None else None),
        "runner_up_score": (runner_up.score
            if runner_up is not None else None),
        "leader_margin": (leader.score - runner_up.score
            if runner_up is not None else None),
        "leader_distinguishable_from_runner_up": (
            _distinguishable(leader, runner_up)
            if runner_up is not None else None),
        "top_ten_spread": (leader.score - top[-1].score
            if total >= 2 else None),
        "tenth_model_id":
            tenth.model_id if tenth is not None else None,
        "eleventh_model_id": (eleventh.model_id
            if eleventh is not None else None),
        "cutoff_gap": (tenth.score - eleventh.score
            if eleventh is not None else None),
        "cutoff_distinguishable": (
            _distinguishable(tenth, eleventh)
            if eleventh is not None else None),
        "adjacent_gaps_top_ten": adjacent,
        "adjacent_pair_count": len(adjacent),
        "adjacent_distinguishable_count":
            len(adjacent_distinguishable),
        "adjacent_indistinguishable_count":
            len(adjacent_indistinguishable),
        "adjacent_unmeasured_count":
            len(adjacent_unmeasured),
        "adjacent_distinguishable_share": adjacent_share,
        "indistinguishable_adjacent_pairs": [
            [pair["higher_id"], pair["lower_id"]]
            for pair in adjacent_indistinguishable],
        "unmeasured_adjacent_pairs": [
            [pair["higher_id"], pair["lower_id"]]
            for pair in adjacent_unmeasured],
        "models_indistinguishable_from_leader":
            indistinguishable_from_leader,
        "indistinguishable_from_leader_count":
            len(indistinguishable_from_leader),
        "g_top_ten": run.g_top_ten,
        "phi_top_ten": run.phi_top_ten,
        "g_full_field": run.g_full_field,
        "g_top_ten_meets_bar": _meets_bar(run.g_top_ten),
        "phi_top_ten_meets_bar":
            _meets_bar(run.phi_top_ten),
        "g_drop_full_to_top_ten": g_drop,
        "full_field_masks_top_ten": masks,
        "summary_present": bool(run.summary_rows),
    }
    return stats


def _fmt(value):
    if value is None:
        return "None"
    return "%.4f" % value


def _matches(claimed, value):
    return abs(claimed - value) <= MAX_CLAIM_GAP + BAR_EPSILON


def _structural_findings(stats):
    reviews = []
    total = stats["total_models"]
    if total == 0:
        reviews.append(
            "no_models_supplied: the receipt cannot "
            "sign READY on an empty model list")
    if stats["short_field"]:
        reviews.append(
            "short_field: only %d model(s) supplied, "
            "fewer than ten, so the top-ten set is "
            "the whole supplied field" % total)
    if stats["thin_field"]:
        reviews.append(
            "thin_field: %d models supplied, fewer "
            "than the twenty-model field the credited "
            "study needed before a top-ten comparison "
            "was meaningful" % total)
    if stats["g_top_ten"] is None:
        reviews.append(
            "g_top_ten_missing: no top-ten relative "
            "reliability coefficient was supplied, so "
            "ranking claims carry no reliability "
            "support")
    elif not stats["g_top_ten_meets_bar"]:
        reviews.append(
            "g_top_ten_below_bar: supplied g_top_ten "
            "%s is below the 0.9 auditor bar"
            % _fmt(stats["g_top_ten"]))
    if stats["phi_top_ten"] is None:
        reviews.append(
            "phi_top_ten_missing: no top-ten absolute "
            "reliability coefficient was supplied, so "
            "score-level claims carry no reliability "
            "support")
    elif not stats["phi_top_ten_meets_bar"]:
        reviews.append(
            "phi_top_ten_below_bar: supplied "
            "phi_top_ten %s is below the 0.9 auditor "
            "bar" % _fmt(stats["phi_top_ten"]))
    if stats["full_field_masks_top_ten"]:
        reviews.append(
            "full_field_masks_top_ten_weakness: "
            "supplied g_full_field %s clears the bar "
            "while supplied g_top_ten %s does not; "
            "the full-field number masks top-ten "
            "weakness"
            % (_fmt(stats["g_full_field"]),
               _fmt(stats["g_top_ten"])))
    cutoff_unmeasured = (
        stats["eleventh_model_id"] is not None
        and stats["cutoff_distinguishable"] is None)
    if stats["adjacent_unmeasured_count"] or cutoff_unmeasured:
        reviews.append(
            "pairwise_distinguishability_unmeasured: "
            "%d adjacent top-ten pair(s) carry no "
            "standard error on both sides%s; "
            "unmeasured is never read as separated"
            % (stats["adjacent_unmeasured_count"],
               " and the cutoff pair is unmeasured"
               if cutoff_unmeasured else ""))
    if stats["adjacent_indistinguishable_count"]:
        reviews.append(
            "adjacent_indistinguishable_pairs: %d of "
            "%d adjacent top-ten pairs cannot be told "
            "apart at the supplied standard errors "
            "(%s)"
            % (stats["adjacent_indistinguishable_count"],
               stats["adjacent_pair_count"],
               ", ".join("%s/%s" % tuple(pair) for pair in
                   stats["indistinguishable_adjacent_"
                         "pairs"])))
    if stats["indistinguishable_from_leader_count"]:
        reviews.append(
            "models_indistinguishable_from_leader: "
            "%d top-ten model(s) cannot be told apart "
            "from leader %s (%s)"
            % (stats["indistinguishable_from_leader_"
                     "count"],
               stats["leader_id"],
               ", ".join(stats[
                   "models_indistinguishable_from_"
                   "leader"])))
    if stats["cutoff_distinguishable"] is False:
        reviews.append(
            "cutoff_gap_indistinguishable: tenth %s "
            "and eleventh %s cannot be told apart, "
            "so top-ten membership itself is shaky"
            % (stats["tenth_model_id"],
               stats["eleventh_model_id"]))
    if not stats["summary_present"]:
        reviews.append(
            "no_headline_presented: no headline claim "
            "was supplied, so there is no headline "
            "for the receipt to sign")
    return reviews


def _g_claim_blocks(prefix, claim_text, stats, blocks):
    if stats["g_top_ten"] is None:
        blocks.append(
            "%s_g_top_ten_missing: %s while no "
            "top-ten relative reliability coefficient "
            "was supplied" % (prefix, claim_text))
    elif not stats["g_top_ten_meets_bar"]:
        blocks.append(
            "%s_g_top_ten_below_bar: %s while "
            "supplied g_top_ten %s is below the 0.9 "
            "auditor bar"
            % (prefix, claim_text,
               _fmt(stats["g_top_ten"])))


def _leader_claim_findings(summary, by_id, stats, blocks):
    claimant = summary.claims_leader
    if claimant is None:
        return
    if claimant not in by_id:
        blocks.append(
            "leader_claim_unknown_model: the headline "
            "claims %r is the leader but that model "
            "was not supplied" % (claimant,))
    elif claimant != stats["leader_id"]:
        blocks.append(
            "leader_claim_not_ranked_first: the "
            "headline claims %r is the leader but "
            "the supplied scores rank %r first"
            % (claimant, stats["leader_id"]))
    else:
        distinguishable = stats[
            "leader_distinguishable_from_runner_up"]
        if distinguishable is False:
            blocks.append(
                "leader_claim_indistinguishable_from_"
                "runner_up: the headline claims %r is "
                "the leader but it cannot be told "
                "apart from runner-up %r at the "
                "supplied standard errors"
                % (claimant, stats["runner_up_id"]))
        elif distinguishable is None:
            blocks.append(
                "leader_claim_distinguishability_"
                "unmeasured: the headline claims %r "
                "is the leader but no runner-up "
                "separation was measured from the "
                "supplied rows" % (claimant,))
    _g_claim_blocks("leader_claim",
        "the headline claims a leader", stats, blocks)


def _beats_claim_findings(summary, by_id, stats, blocks):
    for winner, loser in summary.claims_beats:
        if winner not in by_id or loser not in by_id:
            blocks.append(
                "beats_claim_unknown_model: the "
                "headline claims %r beats %r but at "
                "least one of those models was not "
                "supplied" % (winner, loser))
        else:
            first = by_id[winner]
            second = by_id[loser]
            if first.score <= second.score + BAR_EPSILON:
                blocks.append(
                    "beats_claim_not_ahead: the "
                    "headline claims %r beats %r but "
                    "the supplied scores are %s and %s"
                    % (winner, loser, _fmt(first.score),
                       _fmt(second.score)))
            distinguishable = _distinguishable(first, second)
            if distinguishable is False:
                blocks.append(
                    "beats_claim_indistinguishable: "
                    "the headline claims %r beats %r "
                    "but the pair cannot be told apart "
                    "at the supplied standard errors"
                    % (winner, loser))
            elif distinguishable is None:
                blocks.append(
                    "beats_claim_distinguishability_"
                    "unmeasured: the headline claims "
                    "%r beats %r but their separation "
                    "was not measured from the "
                    "supplied rows" % (winner, loser))
        _g_claim_blocks("beats_claim",
            "the headline claims one model beats "
            "another", stats, blocks)


def _ranking_claim_findings(summary, stats, blocks):
    if not summary.claims_reliable_ranking:
        return
    if stats["total_models"] < 2:
        blocks.append(
            "reliable_ranking_claim_too_few_models: "
            "the headline claims a reliable ranking "
            "but fewer than two models were supplied")
    if stats["adjacent_indistinguishable_count"]:
        blocks.append(
            "reliable_ranking_claim_adjacent_"
            "indistinguishable: the headline claims "
            "a reliable top-ten order while %d "
            "adjacent pair(s) cannot be told apart "
            "(%s)"
            % (stats["adjacent_indistinguishable_"
                     "count"],
               ", ".join("%s/%s" % tuple(pair) for pair
                   in stats["indistinguishable_"
                            "adjacent_pairs"])))
    if stats["adjacent_unmeasured_count"]:
        blocks.append(
            "reliable_ranking_claim_adjacent_"
            "unmeasured: the headline claims a "
            "reliable top-ten order while %d "
            "adjacent pair(s) carry no standard "
            "error on both sides"
            % stats["adjacent_unmeasured_count"])
    _g_claim_blocks("reliable_ranking_claim",
        "the headline claims a reliable ranking",
        stats, blocks)


def _absolute_claim_findings(summary, by_id, stats, blocks):
    for model_id, claimed in summary.claims_absolute_score:
        if model_id not in by_id:
            blocks.append(
                "absolute_claim_unknown_model: the "
                "headline claims %r scores %s but "
                "that model was not supplied"
                % (model_id, _fmt(claimed)))
        elif not _matches(claimed, by_id[model_id].score):
            blocks.append(
                "absolute_claim_score_mismatch: the "
                "headline claims %r scores %s but "
                "the supplied score is %s, more than "
                "half a point away"
                % (model_id, _fmt(claimed),
                   _fmt(by_id[model_id].score)))
        if stats["phi_top_ten"] is None:
            blocks.append(
                "absolute_claim_phi_top_ten_missing: "
                "the headline claims an absolute "
                "score while no top-ten absolute "
                "reliability coefficient was supplied")
        elif not stats["phi_top_ten_meets_bar"]:
            blocks.append(
                "absolute_claim_phi_top_ten_below_"
                "bar: the headline claims an absolute "
                "score while supplied phi_top_ten %s "
                "is below the 0.9 auditor bar"
                % _fmt(stats["phi_top_ten"]))


def _margin_claim_findings(summary, stats, blocks):
    claimed = summary.claimed_leader_margin
    if claimed is None:
        return
    margin = stats["leader_margin"]
    if margin is None:
        blocks.append(
            "claimed_margin_without_measurement: "
            "claimed leader margin %s but fewer than "
            "two models were supplied, so no margin "
            "was measured" % _fmt(claimed))
    elif not _matches(claimed, margin):
        blocks.append(
            "claimed_leader_margin_mismatch: claimed "
            "leader margin %s differs from "
            "recomputed margin %s by more than half "
            "a point" % (_fmt(claimed), _fmt(margin)))


def _leader_supported(stats):
    return bool(
        stats["leader_id"] is not None
        and stats["leader_distinguishable_from_"
                  "runner_up"] is True
        and stats["g_top_ten_meets_bar"])


def _rate_claim_findings(summary, stats, blocks):
    claimed = summary.claimed_rate
    if claimed is None:
        return
    label = summary.claimed_label
    if label is None:
        key = "leader_score"
        label = "claimed_rate"
        generic = False
    else:
        normalised = _normalise_key(label)
        generic = normalised in _GENERIC_LABELS
        key = CLAIM_LABELS.get(normalised)
        if key is None:
            blocks.append(
                "unrecognised_claim_label: claimed "
                "label %r does not name a quantity "
                "this receipt recomputes" % (label,))
            return
    value = stats[key]
    if value is None:
        blocks.append(
            "headline_without_measurement: claimed "
            "%s %s but the supplied rows do not "
            "measure that quantity"
            % (label, _fmt(claimed)))
        return
    if generic and not _leader_supported(stats):
        blocks.append(
            "generic_headline_over_unsupported_"
            "leader: generic headline %r promises "
            "the leader score, but the leader is "
            "unsupported by separation or by "
            "supplied g_top_ten" % (label,))
        return
    if not _matches(claimed, value):
        blocks.append(
            "claimed_rate_mismatch: claimed %s %s "
            "differs from recomputed %s %s by more "
            "than half a point"
            % (label, _fmt(claimed), key, _fmt(value)))


def _claim_findings(run, stats, blocks):
    by_id = dict((row.model_id, row) for row in run.models)
    for summary in run.summary_rows:
        _leader_claim_findings(summary, by_id, stats, blocks)
        _beats_claim_findings(summary, by_id, stats, blocks)
        _ranking_claim_findings(summary, stats, blocks)
        _absolute_claim_findings(
            summary, by_id, stats, blocks)
        _margin_claim_findings(summary, stats, blocks)
        _rate_claim_findings(summary, stats, blocks)


@dataclass
class TopTenReliabilityReceipt(object):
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


def audit_top_ten_reliability(run, name=None):
    """Audit one supplied top-ten reliability case.

    Accepts a TopTenReliabilityRun, a run dict
    (nested or flat summary), or a bare list of
    model rows. Verdict is BLOCK when any
    finding blocks, else REVIEW when any
    finding reviews, else READY.
    """
    run = _as_run(run, name=name)
    stats = _case_stats(run)
    blocks = []
    reviews = _structural_findings(stats)
    _claim_findings(run, stats, blocks)
    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    stats["auditor_bars"] = {
        "reliability_bar": RELIABILITY_BAR,
        "distinguishability_z": DISTINGUISHABILITY_Z,
        "max_claim_gap": MAX_CLAIM_GAP,
        "note": "auditor bars, not paper findings",}
    stats["quantity_bases"] = dict(QUANTITY_BASES)
    return TopTenReliabilityReceipt(name=run.name,
        verdict=verdict, synthetic=run.synthetic,
        stats=stats, blocks=blocks, reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_top_ten_reliability


def top_ten_breakdown(run):
    """Per-quantity recomputed top-ten values."""
    stats = audit_top_ten_reliability(run).stats
    keys = ("total_models", "top_ten_count",
        "short_field", "thin_field",
        "leader_id", "leader_score", "runner_up_id",
        "leader_margin",
        "leader_distinguishable_from_runner_up",
        "top_ten_spread", "cutoff_gap",
        "cutoff_distinguishable",
        "adjacent_pair_count",
        "adjacent_distinguishable_count",
        "adjacent_indistinguishable_count",
        "adjacent_unmeasured_count",
        "adjacent_distinguishable_share",
        "indistinguishable_from_leader_count",
        "g_top_ten", "phi_top_ten", "g_full_field",
        "g_top_ten_meets_bar", "phi_top_ten_meets_bar",
        "full_field_masks_top_ten")
    return dict((key, stats[key]) for key in keys)


def summary(receipt):
    """One-line plain summary of the case."""
    stats = receipt.stats
    lines = ["%s: %s (synthetic=%s)" % (
        receipt.name, receipt.verdict, receipt.synthetic)]
    lines.append("models %d leader %s margin %s "
        "g-top-ten %s indistinguishable-from-leader %d" % (
            stats["total_models"],
            stats["leader_id"],
            _fmt(stats["leader_margin"]),
            _fmt(stats["g_top_ten"]),
            stats["indistinguishable_from_leader_count"]))
    return "\n".join(lines)


def _field(count=20, overrides=None, standard_error=0.001):
    """Deterministic synthetic supplied field.

    Models m01 onward score 0.95 down by 0.01
    each, so every adjacent gap is 0.01 and a
    0.001 standard error separates every pair.
    overrides maps a zero-based index to a
    replacement score.
    """
    overrides = overrides or {}
    models = []
    for index in range(count):
        score = overrides.get(index, 0.95 - 0.01 * index)
        models.append(ModelRow(
            model_id="m%02d" % (index + 1),
            score=round(score, 6),
            standard_error=standard_error))
    return models


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, models, claims=None, **kwargs):
    defaults = {"g_top_ten": 0.95, "phi_top_ten": 0.94,
        "g_full_field": 0.96}
    defaults.update(kwargs)
    return TopTenReliabilityRun(name=name,
        benchmark="synthetic_benchmark", models=models,
        summary=_claims() if claims is None else claims,
        synthetic=True, **defaults)


def reference_scenarios():
    """Synthetic reference scenarios.

    Each entry is one supplied case with
    round numbers: twenty models scoring 0.95
    down by 0.01 with 0.001 standard errors,
    supplied g_top_ten 0.95, phi_top_ten 0.94,
    and g_full_field 0.96, unless stated. Tests
    pin the verdict and headline numbers of
    every scenario. Labelled synthetic; not
    measurements of any model, agent, or
    benchmark.
    """
    clean = _field()
    # Runner-up 0.001 behind the leader: inside
    # the 0.0028 separation the supplied standard
    # errors require, so the pair is
    # indistinguishable. Every other adjacent
    # gap stays 0.01.
    photo_finish = _field(overrides={1: 0.949, 2: 0.93})
    # Eleventh 0.001 behind tenth: the cutoff
    # cannot separate top-ten membership.
    shaky_cutoff = _field(overrides={10: 0.859, 11: 0.84})
    return [
        _scenario("clean_top_ten_ready", clean,
            claims=_claims(claims_leader="m01",
                claims_beats=[["m01", "m02"]],
                claims_reliable_ranking=True,
                claims_absolute_score=[["m01", 0.95]],
                claimed_leader_margin=0.01)),
        _scenario("leader_indistinguishable_block",
            photo_finish,
            claims=_claims(claims_leader="m01")),
        _scenario("g_below_bar_leader_block", clean,
            claims=_claims(claims_leader="m01"),
            g_top_ten=0.80),
        _scenario("missing_g_leader_block", clean,
            claims=_claims(claims_leader="m01"),
            g_top_ten=None),
        _scenario("reliable_ranking_indistinguishable_"
            "block", photo_finish,
            claims=_claims(claims_reliable_ranking=True)),
        _scenario("absolute_claim_phi_block", clean,
            claims=_claims(
                claims_absolute_score=[["m01", 0.95]]),
            phi_top_ten=0.70),
        _scenario("claimed_margin_mismatch_block", clean,
            claims=_claims(claimed_leader_margin=0.05)),
        _scenario("generic_headline_unsupported_leader_"
            "block", photo_finish,
            claims=_claims(claimed_rate=0.95,
                claimed_label="overall")),
        _scenario("short_field_review", _field(count=6)),
        _scenario("cutoff_shaky_review", shaky_cutoff),
        _scenario("full_field_masking_review", clean,
            g_top_ten=0.82, g_full_field=0.97),
        _scenario("empty_case_review", [],
            g_top_ten=None, phi_top_ten=None,
            g_full_field=None),
        _scenario("beats_claim_ready", clean,
            claims=_claims(claims_beats=[["m01", "m02"]])),
        _scenario("beats_claim_reversed_block", clean,
            claims=_claims(claims_beats=[["m02", "m01"]])),
        _scenario("se_unmeasured_leader_block",
            _field(standard_error=None),
            claims=_claims(claims_leader="m01")),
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
        receipt = audit_top_ten_reliability(run)
        stats = receipt.stats
        rows.append({"module": "top_ten_reliability_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_models": stats["total_models"],
            "leader_id": stats["leader_id"],
            "leader_margin": stats["leader_margin"],
            "top_ten_spread": stats["top_ten_spread"],
            "cutoff_gap": stats["cutoff_gap"],
            "adjacent_distinguishable_share":
                stats["adjacent_distinguishable_share"],
            "indistinguishable_from_leader_count":
                stats["indistinguishable_from_leader_"
                      "count"],
            "g_top_ten": stats["g_top_ten"],
            "phi_top_ten": stats["phi_top_ten"],
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date,})
    return rows


__all__ = ["ModelRow", "SummaryRow",
    "TopTenReliabilityRun", "TopTenReliabilityReceipt",
    "audit_top_ten_reliability", "audit_run",
    "top_ten_breakdown", "summary",
    "reference_scenarios", "reference_runs",
    "labeled_rows", "QUANTITY_BASES",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS",
    "RELIABILITY_BAR", "DISTINGUISHABILITY_Z",
    "MAX_CLAIM_GAP", "TOP_TEN_SIZE",
    "THIN_FIELD_MIN_MODELS",]
