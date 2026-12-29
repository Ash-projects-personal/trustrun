"""View miss receipt.

Prior art, credited, not claimed. Lau et al.
(arXiv:2612.02456, submitted 1 December 2026,
Knowing Where Is Not Enough: Evaluating
Multimodal Evidence Acquisition in Search
Agents) introduce InSite-Bench: 802 tasks across
145 real websites, each with a starting URL and
a source boundary, scored by exact match (EM)
and LLM-judged accuracy across models and agent
harnesses. Their finding is that agents can
reach the right resource yet fail to inspect
the views or moments needed to answer. The
abstract says evaluation code will be
open-sourced soon; the dataset is on Hugging
Face. The benchmark, the evidence-acquisition
framing, and every number in that paper are
theirs, not claimed. Decision-checkpoint
auditing (arXiv:2609.38670) owns the
exposure-versus-inspection distinction for
agent decisions. Generic trace-audit receipts
also exist as products (for example CAUM
Receipt and xenon-harness, both vendor pages
accessed 2026-12-28); they audit session logs
and structural progress, not evidence-view
coverage, and nothing about them is claimed
or relied on here.

An internal teardown of the public InSite-Bench
release (2026-12-08, this project's own
measurement, not a claim from the paper) found
no view or moment ground truth in the release
(the evidence index is internal), exact match
rejecting every formatting perturbation tried,
741 of 802 tasks carrying a single accepted
reference, and 6 of 62 sampled start URLs
returning 404 one week after release. Those
four gaps shape this receipt: view coverage is
only as real as its labels, EM can be brittle
in ways judged accuracy hides, a single
reference makes EM fragile by construction,
and dead sources quietly shrink the pool.

The unclaimed slice built here is an auditor
receipt over supplied labeled search-agent
runs. Page discovery, evidence-view capture,
and answer correctness are scored on separate
denominators, never blended into one success
rate: page-hit rate over all records,
view-capture and view-miss rates over labeled
page hits only, and answer accuracy overall
and conditional on the view being captured,
missed, or the page never found. A correct
answer after a missed view is reported, not
celebrated: it is a guess, leakage, or a task
that never needed the evidence, and a high
rate of it means the pool does not test
evidence acquisition. When two harnesses ran
the same tasks, the receipt checks whether
their ranking flips between answer accuracy
and view coverage, and between exact match
and judged accuracy; a ranking that depends
on which quantity you read is not a ranking.
Exact-match brittleness is the share of
formatting-only perturbations that flip an
exact match, and judge rescue is the share of
correct answers exact match rejected, so the
EM-versus-judge gap is accounted, not just
observed. Single-reference fragility is the
share of tasks with one accepted reference,
counted per task, not per record, so running
more harnesses cannot dilute it. Dead-source
share is counted over records whose source
liveness was labeled. Claimed headline rates
are checked against the measured quantities,
and conflation is detected by name: a headline
labelled accuracy that matches the page-hit
rate or the view-capture rate but not answer
accuracy blocks, naming the quantity it
actually matches. Finding the page is not
answering the question, and this receipt
checks the label as well as the value.

Definitions, stated plainly. Each record is
one harness running one task: whether the gold
page was found, whether the gold evidence
view or span was captured (None when view
ground truth was not labeled, which excludes
the record from view rates and is counted,
never scored as a miss or a capture), whether
the answer was correct under judging, whether
it exact-matched an accepted reference (None
when EM was not scored), the outcomes of
formatting-only perturbations of an exact-
matching answer (True when EM survived), how
many accepted references the task carries
(None when unknown), and whether the source
was alive (None when unlabeled). A captured
view without the page, an exact match on an
incorrect answer, and perturbations of an
answer that never exact-matched are rejected
as incoherent records, not silently repaired.
Undefined rates are None, never zero: no
labeled page hits means the view-miss rate
does not exist, and reporting it as zero would
sign a coverage claim nobody measured.

Scope: a deterministic audit over supplied
records. It runs no model, no agent, and no
browser; labels, perturbations, and claims are
supplied by whoever ran the search. Thresholds
are auditor bars set here, not findings from
the credited studies. The reference arms are
deterministic synthetic stub arms with round
counts, labelled synthetic, modelling the
shapes (a clean search agent, a view-miss-
heavy agent, two harnesses whose ranking flips
between accuracy and view coverage, brittle
exact match, single-reference fragility, an
inflated headline, a small pool, a pool where
the page is almost never found) so the receipt
logic can be tested. They are not measurements
of any model or harness.
"""

# Auditor bars. These are bars set here for when
# a receipt may sign READY, not findings from
# the credited studies. The view-miss bar is
# the centre of the receipt: an agent that
# finds the page and then misses the evidence
# view on more than a quarter of labeled page
# hits has a coverage problem no headline
# accuracy can paper over.
MIN_TASKS = 20
MIN_LABELED_PAGE_HITS = 20
MIN_PERTURBATION_TRIALS = 20
MIN_PAGE_HIT_BLOCK = 0.50
MIN_PAGE_HIT_REVIEW = 0.80
MAX_VIEW_MISS_BLOCK = 0.25
MAX_VIEW_MISS_REVIEW = 0.10
MIN_ACCURACY_BLOCK = 0.50
MIN_ACCURACY_REVIEW = 0.80
# Accuracy after a missed view: some tasks are
# answerable from the page alone, so a small
# rate is normal. Past half, the pool is mostly
# not testing evidence acquisition; past three
# quarters, correct answers are arriving without
# the evidence the task was built around.
MAX_ACCURACY_WITHOUT_VIEW_REVIEW = 0.50
MAX_ACCURACY_WITHOUT_VIEW_BLOCK = 0.75
# The captured-minus-missed accuracy gap is
# reported and reviewed when small, because a
# view that does not change answers is either
# not the gold view or not being used. It
# carries no block of its own: the view-miss
# and accuracy bars already block the pools
# where the gap collapses for bad reasons.
MIN_VIEW_GAP_REVIEW = 0.10
# Formatting-only perturbations should never
# flip an exact match. A tenth flipping means
# EM is measuring typography; a quarter means
# the EM headline is not comparable across
# harnesses that format differently.
MAX_BRITTLENESS_REVIEW = 0.10
MAX_BRITTLENESS_BLOCK = 0.25
# Single-reference tasks make EM fragile by
# construction: one accepted phrasing, every
# other correct phrasing rejected. Past nine
# tenths single-reference, EM is a formatting
# lottery and the receipt will not sign it.
MAX_SINGLE_REFERENCE_REVIEW = 0.75
MAX_SINGLE_REFERENCE_BLOCK = 0.90
MAX_DEAD_SOURCE_REVIEW = 0.02
MAX_DEAD_SOURCE_BLOCK = 0.10
# Unlabeled views among page hits: the receipt
# can only sign coverage it can see. A tenth
# unlabeled is a review; none labeled at all
# leaves the view-miss rate undefined, which
# is also a review, never a silent zero.
MAX_VIEW_UNLABELED_REVIEW = 0.10
# EM-versus-judged gap: judged accuracy minus
# exact-match rate. A wide gap means the two
# scorers are telling different stories and
# whichever headline was picked needs the
# other one beside it.
MAX_EM_JUDGE_GAP_REVIEW = 0.15
# A harness ranking flip needs both differences
# past this margin, so a one-task wobble on
# either quantity is not reported as a flip.
FLIP_MARGIN = 0.02
# A claimed rate may differ from the measured
# rate by rounding, not by substance. The same
# tolerance decides whether a claim matches a
# quantity it was not labelled as.
MAX_CLAIM_GAP = 0.02

# Claim keys an operator may assert. headline is
# a single advertised number; headline_label
# says what it is advertised as, which is what
# makes conflation checkable.
CLAIM_KEYS = (
    "page_hit_rate",
    "view_capture_rate",
    "view_miss_rate",
    "answer_accuracy",
    "exact_match_rate",
    "headline",
    "headline_label",
)
# Headline labels, normalised, mapped to the
# quantity each label promises. Accuracy
# promises answer accuracy: what the agent
# answered, not where it navigated. Evidence
# coverage promises view capture given the
# page, not page discovery.
HEADLINE_LABELS = {
    "accuracy": "answer_accuracy",
    "answer_accuracy": "answer_accuracy",
    "task_success": "answer_accuracy",
    "success_rate": "answer_accuracy",
    "page_hit_rate": "page_hit_rate",
    "page_hit": "page_hit_rate",
    "discovery": "page_hit_rate",
    "discovery_rate": "page_hit_rate",
    "view_capture_rate": "view_capture_rate",
    "view_capture": "view_capture_rate",
    "view_coverage": "view_capture_rate",
    "evidence_coverage": "view_capture_rate",
    "evidence_capture": "view_capture_rate",
    "view_miss_rate": "view_miss_rate",
    "view_miss": "view_miss_rate",
    "exact_match_rate": "exact_match_rate",
    "exact_match": "exact_match_rate",
    "em": "exact_match_rate",
}
# Quantities a mislabelled headline can match.
_RATE_QUANTITIES = (
    "page_hit_rate",
    "view_capture_rate",
    "answer_accuracy",
    "exact_match_rate",
)

PRIOR_ART_REGISTRY = (
    {
        "name": "InSite-Bench (Lau et al.)",
        "source": "arXiv:2612.02456",
        "date": "2026-12-01",
        "owns": (
            "802 within-site evidence-acquisition "
            "tasks across 145 websites with start "
            "URLs and source boundaries, EM and "
            "LLM-judged scoring across models and "
            "harnesses, and the finding that agents "
            "reach the right resource yet miss the "
            "views or moments needed to answer; "
            "evaluation code announced as coming "
            "soon in the abstract"),
        "not_claimed": (
            "the benchmark, the framing, and "
            "every number in the paper"),
    },
    {
        "name": "InSite-Bench release teardown",
        "source": (
            "internal teardown of the public "
            "release, this project"),
        "date": "2026-12-08",
        "owns": (
            "measured gaps in the public release: "
            "no view or moment ground truth "
            "(evidence index internal), EM "
            "rejecting every formatting "
            "perturbation tried, 741 of 802 tasks "
            "single-reference, 6 of 62 sampled "
            "start URLs returning 404 a week "
            "after release"),
        "not_claimed": (
            "any claim about the paper itself; "
            "these are release measurements, "
            "not findings Lau et al. reported"),
    },
    {
        "name": "decision-checkpoint auditing",
        "source": "arXiv:2609.38670",
        "date": "2026",
        "owns": (
            "the exposure-versus-inspection "
            "distinction for agent decision "
            "checkpoints"),
        "not_claimed": (
            "the distinction and that audit "
            "framing"),
    },
    {
        "name": "generic trace-audit receipts",
        "source": (
            "CAUM Receipt and xenon-harness "
            "vendor pages, accessed 2026-12-28"),
        "date": "2026-12-28",
        "owns": (
            "commercial session-log and "
            "structural-progress audit receipts "
            "for coding agents; neither audits "
            "evidence-view coverage for search "
            "agents"),
        "not_claimed": (
            "those products and their receipts; "
            "vendor-reported, not verified here"),
    },
)


def _check_id(label, value):
    if not isinstance(value, str) or not value:
        raise ValueError(
            "%s must be a non-empty string" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    return _check_bool(label, value)


def _check_rate(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number or None" % label)
    if value != value or value in (
            float("inf"), float("-inf")):
        raise ValueError(
            "%s must be finite" % label)
    if value < 0.0 or value > 1.0:
        raise ValueError(
            "%s must be between 0 and 1" % label)
    return float(value)


def _check_reference_count(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(
            value, int):
        raise ValueError(
            "%s must be an int or None" % label)
    if value < 1:
        raise ValueError(
            "%s must be at least 1: a task with "
            "no accepted reference cannot be "
            "scored" % label)
    return value


class SearchRecord(object):
    """One harness running one search task.

    page_found: the gold page or resource was
    reached. view_captured: the gold evidence
    view or span was inspected, or None when
    view ground truth was not labeled.
    answer_correct: judged correctness.
    exact_match: EM against the accepted
    references, or None when EM was not scored.
    perturbations: outcomes of formatting-only
    perturbations of an exact-matching answer,
    True when EM survived the perturbation.
    reference_count: accepted references for
    the task, or None when unknown.
    source_alive: the start source was live, or
    None when liveness was not labeled.
    """

    def __init__(self, task_id, harness_id,
                 page_found, view_captured,
                 answer_correct, exact_match=None,
                 perturbations=(),
                 reference_count=None,
                 source_alive=None):
        self.task_id = _check_id("task_id", task_id)
        self.harness_id = _check_id(
            "harness_id", harness_id)
        label = "task %s harness %s" % (
            task_id, harness_id)
        self.page_found = _check_bool(
            label + " page_found", page_found)
        self.view_captured = _check_optional_bool(
            label + " view_captured", view_captured)
        self.answer_correct = _check_bool(
            label + " answer_correct", answer_correct)
        self.exact_match = _check_optional_bool(
            label + " exact_match", exact_match)
        if perturbations is None:
            perturbations = ()
        if not isinstance(perturbations, (list, tuple)):
            raise ValueError(
                "%s perturbations must be a list "
                "of bools" % label)
        self.perturbations = tuple(
            _check_bool(
                label + " perturbation outcome", x)
            for x in perturbations)
        self.reference_count = _check_reference_count(
            label + " reference_count",
            reference_count)
        self.source_alive = _check_optional_bool(
            label + " source_alive", source_alive)
        # Incoherent records are rejected, not
        # repaired: each one would quietly move
        # a rate if it were scored as supplied.
        if self.view_captured and not self.page_found:
            raise ValueError(
                "%s captured the evidence view "
                "without finding the page" % label)
        if self.exact_match and not (
                self.answer_correct):
            raise ValueError(
                "%s exact-matched but is marked "
                "incorrect: EM credit is a subset "
                "of judged correctness" % label)
        if self.perturbations and not (
                self.exact_match):
            raise ValueError(
                "%s carries formatting "
                "perturbations but did not "
                "exact-match: brittleness is only "
                "defined on an exact match" % label)


def _as_record(record):
    if isinstance(record, SearchRecord):
        return record
    if isinstance(record, dict):
        return SearchRecord(
            record["task_id"],
            record["harness_id"],
            record["page_found"],
            record.get("view_captured"),
            record["answer_correct"],
            record.get("exact_match"),
            record.get("perturbations", ()),
            record.get("reference_count"),
            record.get("source_alive"))
    raise ValueError(
        "record must be a SearchRecord or a dict")


def _as_claimed(claimed):
    if claimed is None:
        return {}
    if not isinstance(claimed, dict):
        raise ValueError("claimed must be a dict")
    unknown = sorted(set(claimed) - set(CLAIM_KEYS))
    if unknown:
        raise ValueError(
            "unknown claimed keys: %s"
            % ", ".join(unknown))
    out = {}
    for key in CLAIM_KEYS:
        if key == "headline_label":
            continue
        if key in claimed:
            out[key] = _check_rate(
                "claimed " + key, claimed[key])
    has_headline = out.get("headline") is not None
    label = claimed.get("headline_label")
    if has_headline and label is None:
        raise ValueError(
            "claimed headline needs a "
            "headline_label: an unlabelled "
            "headline cannot be checked for "
            "conflation")
    if label is not None and not has_headline:
        raise ValueError(
            "claimed headline_label without a "
            "headline value")
    if label is not None:
        if not isinstance(label, str) or (
                label.strip().lower()
                not in HEADLINE_LABELS):
            raise ValueError(
                "headline_label must be one of %r"
                % (tuple(sorted(HEADLINE_LABELS)),))
        out["headline_label"] = label.strip().lower()
    return out


class SearchRun(object):
    """A pool of labeled search-agent records.

    Records may span several harnesses over the
    same tasks, which is what makes harness
    ranking flips checkable. claimed is what
    the operator asserts before the audit; a
    claim is never used as evidence for itself.
    """

    def __init__(self, name, records, claimed=None,
                 synthetic=False):
        self.name = _check_id("name", name)
        self.records = tuple(
            _as_record(r) for r in records)
        if not self.records:
            raise ValueError(
                "run %s must carry at least one "
                "record" % name)
        keys = [
            (r.task_id, r.harness_id)
            for r in self.records]
        if len(set(keys)) != len(keys):
            raise ValueError(
                "task/harness pairs must be "
                "unique in run %s" % name)
        self.claimed = _as_claimed(claimed)
        self.synthetic = _check_bool(
            "synthetic", synthetic)


def _as_run(run):
    if isinstance(run, SearchRun):
        return run
    if isinstance(run, dict):
        return SearchRun(
            run["name"], run["records"],
            run.get("claimed"),
            run.get("synthetic", False))
    raise ValueError(
        "run must be a SearchRun or a dict")


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _record_facts(record):
    trials = len(record.perturbations)
    flips = sum(
        1 for x in record.perturbations if not x)
    return {
        "task_id": record.task_id,
        "harness_id": record.harness_id,
        "page_found": record.page_found,
        "view_captured": record.view_captured,
        "answer_correct": record.answer_correct,
        "exact_match": record.exact_match,
        "perturbation_trials": trials,
        "perturbation_flips": flips,
        "reference_count": record.reference_count,
        "source_alive": record.source_alive,
    }


def _subset_stats(records):
    """Rates for one record subset, each on its
    own denominator. Used for the pooled pool
    and for each harness separately, so the
    per-harness table cannot drift from the
    pooled definitions."""
    page_hits = [
        r for r in records if r.page_found]
    labeled_hits = [
        r for r in page_hits
        if r.view_captured is not None]
    captured = [
        r for r in labeled_hits if r.view_captured]
    missed = [
        r for r in labeled_hits
        if not r.view_captured]
    no_page = [
        r for r in records if not r.page_found]
    em_labeled = [
        r for r in records
        if r.exact_match is not None]
    correct = [
        r for r in records if r.answer_correct]
    rescued = [
        r for r in correct
        if r.exact_match is False]
    trials = sum(
        len(r.perturbations) for r in records)
    flips = sum(
        1 for r in records
        for x in r.perturbations if not x)
    alive_labeled = [
        r for r in records
        if r.source_alive is not None]
    view_capture = _rate(
        len(captured), len(labeled_hits))
    accuracy = _rate(len(correct), len(records))
    em_rate = _rate(
        sum(1 for r in em_labeled if r.exact_match),
        len(em_labeled))
    acc_captured = _rate(
        sum(1 for r in captured
            if r.answer_correct),
        len(captured))
    acc_missed = _rate(
        sum(1 for r in missed
            if r.answer_correct),
        len(missed))
    return {
        "records": len(records),
        "page_hits": len(page_hits),
        "page_hit_rate": _rate(
            len(page_hits), len(records)),
        "labeled_page_hits": len(labeled_hits),
        "unlabeled_page_hits": (
            len(page_hits) - len(labeled_hits)),
        "view_unlabeled_share": _rate(
            len(page_hits) - len(labeled_hits),
            len(page_hits)),
        "view_captured": len(captured),
        "view_missed": len(missed),
        "view_capture_rate": view_capture,
        "view_miss_rate": (
            None if view_capture is None
            else 1.0 - view_capture),
        "answer_accuracy": accuracy,
        "accuracy_given_view_captured":
            acc_captured,
        "accuracy_given_view_missed": acc_missed,
        "accuracy_given_no_page": _rate(
            sum(1 for r in no_page
                if r.answer_correct),
            len(no_page)),
        "view_gap": (
            None if acc_captured is None
            or acc_missed is None
            else acc_captured - acc_missed),
        "em_labeled_records": len(em_labeled),
        "exact_match_rate": em_rate,
        "em_judge_gap": (
            None if em_rate is None
            or accuracy is None
            else accuracy - em_rate),
        "judge_rescue_rate": _rate(
            len(rescued), len(correct)),
        "judge_rescued_records": len(rescued),
        "perturbation_trials": trials,
        "perturbation_flips": flips,
        "exact_match_brittleness": _rate(
            flips, trials),
        "source_labeled_records": len(alive_labeled),
        "dead_sources": sum(
            1 for r in alive_labeled
            if not r.source_alive),
        "dead_source_share": _rate(
            sum(1 for r in alive_labeled
                if not r.source_alive),
            len(alive_labeled)),
    }


def _task_reference_stats(records):
    """Single-reference fragility per task.

    Reference count is a property of the task,
    so it is counted once per task however many
    harnesses ran it. The same task carrying
    different counts in different records is a
    labeling inconsistency, reported by name;
    the first labeled count is used for the
    share so the number stays defined.
    """
    by_task = {}
    inconsistent = []
    for record in records:
        if record.reference_count is None:
            continue
        known = by_task.get(record.task_id)
        if known is None:
            by_task[record.task_id] = (
                record.reference_count)
        elif known != record.reference_count:
            if record.task_id not in inconsistent:
                inconsistent.append(record.task_id)
    task_ids = sorted(set(
        r.task_id for r in records))
    single = sum(
        1 for count in by_task.values()
        if count == 1)
    return {
        "tasks": len(task_ids),
        "task_ids": task_ids,
        "reference_labeled_tasks": len(by_task),
        "reference_unlabeled_tasks": (
            len(task_ids) - len(by_task)),
        "single_reference_tasks": single,
        "single_reference_share": _rate(
            single, len(by_task)),
        "reference_inconsistent_tasks":
            sorted(inconsistent),
    }


def _harness_flips(records, by_harness):
    """Ranking flips between harness pairs.

    A pair is only comparable when both
    harnesses ran the same task set; otherwise
    the pair is listed untestable with the
    reason, because a flip across different
    pools is a pool difference, not a harness
    difference. A flip needs opposite strict
    orders on both quantities, each past
    FLIP_MARGIN.
    """
    harness_ids = sorted(by_harness)
    task_sets = dict(
        (h, sorted(set(
            r.task_id for r in records
            if r.harness_id == h)))
        for h in harness_ids)
    flips = []
    em_judge_flips = []
    untestable = []
    for i, first in enumerate(harness_ids):
        for second in harness_ids[i + 1:]:
            if task_sets[first] != task_sets[second]:
                untestable.append({
                    "harness_a": first,
                    "harness_b": second,
                    "reason": (
                        "task sets differ (%d "
                        "against %d tasks): "
                        "rankings across different "
                        "pools are not comparable"
                        % (len(task_sets[first]),
                           len(task_sets[second]))),
                })
                continue
            a = by_harness[first]
            b = by_harness[second]
            pairs = (
                ("answer_accuracy",
                 "view_capture_rate", flips),
                ("exact_match_rate",
                 "answer_accuracy",
                 em_judge_flips),
            )
            for key_x, key_y, sink in pairs:
                values = (
                    a[key_x], b[key_x],
                    a[key_y], b[key_y])
                if None in values:
                    untestable.append({
                        "harness_a": first,
                        "harness_b": second,
                        "reason": (
                            "%s or %s undefined for "
                            "one harness"
                            % (key_x, key_y)),
                    })
                    continue
                diff_x = a[key_x] - b[key_x]
                diff_y = a[key_y] - b[key_y]
                if (abs(diff_x) > FLIP_MARGIN
                        and abs(diff_y) > FLIP_MARGIN
                        and (diff_x > 0) != (
                            diff_y > 0)):
                    sink.append({
                        "harness_a": first,
                        "harness_b": second,
                        key_x + "_a": a[key_x],
                        key_x + "_b": b[key_x],
                        key_y + "_a": a[key_y],
                        key_y + "_b": b[key_y],
                    })
    return flips, em_judge_flips, untestable


def _stats(run):
    records = run.records
    pooled = _subset_stats(records)
    pooled.update(_task_reference_stats(records))
    harness_ids = sorted(set(
        r.harness_id for r in records))
    by_harness = dict(
        (h, _subset_stats([
            r for r in records
            if r.harness_id == h]))
        for h in harness_ids)
    flips, em_judge_flips, untestable = (
        _harness_flips(records, by_harness))
    pooled["harnesses"] = harness_ids
    pooled["by_harness"] = by_harness
    pooled["harness_flips"] = flips
    pooled["em_judge_flips"] = em_judge_flips
    pooled["flip_untestable_pairs"] = untestable
    return pooled


def _claim_checks(blocks, reviews, claimed, pooled):
    """Check claimed values against measured ones.

    Rates block when claimed over measured by
    more than tolerance. View-miss rate blocks
    the other way: claiming fewer misses than
    measured. A claim whose quantity was not
    measured is a coverage review, never a
    pass. The headline additionally gets the
    conflation check: matching a quantity it
    was not labelled as, while missing the one
    it was, blocks naming the matched quantity.
    """
    for key in _RATE_QUANTITIES:
        if key not in claimed:
            continue
        value = claimed[key]
        measured = pooled[key]
        if value is None:
            continue
        if measured is None:
            reviews.append(
                "claimed %s %.4f but %s was not "
                "measured in this pool: the claim "
                "is untestable here"
                % (key, value, key))
        elif value - measured > MAX_CLAIM_GAP:
            blocks.append(
                "claimed %s %.4f against measured "
                "%.4f: gap %.4f over %.2f"
                % (key, value, measured,
                   value - measured, MAX_CLAIM_GAP))
    if claimed.get("view_miss_rate") is not None:
        value = claimed["view_miss_rate"]
        measured = pooled["view_miss_rate"]
        if measured is None:
            reviews.append(
                "claimed view_miss_rate %.4f but "
                "view-miss rate is undefined in "
                "this pool: the claim is "
                "untestable here" % value)
        elif measured - value > MAX_CLAIM_GAP:
            blocks.append(
                "claimed view_miss_rate %.4f "
                "against measured %.4f: misses "
                "understated by %.4f over %.2f"
                % (value, measured,
                   measured - value, MAX_CLAIM_GAP))
    headline = claimed.get("headline")
    if headline is None:
        return
    label = claimed["headline_label"]
    promised = HEADLINE_LABELS[label]
    measured = pooled[promised]
    if measured is None:
        reviews.append(
            "headline %.4f labelled %s but %s "
            "was not measured in this pool: the "
            "claim is untestable here"
            % (headline, label, promised))
        return
    if promised == "view_miss_rate":
        gap = measured - headline
        if gap > MAX_CLAIM_GAP:
            blocks.append(
                "headline %.4f labelled %s "
                "against measured view_miss_rate "
                "%.4f: misses understated by "
                "%.4f over %.2f"
                % (headline, label, measured, gap,
                   MAX_CLAIM_GAP))
        return
    if headline - measured <= MAX_CLAIM_GAP:
        return
    matched = [
        key for key in _RATE_QUANTITIES
        if key != promised
        and pooled[key] is not None
        and abs(headline - pooled[key])
        <= MAX_CLAIM_GAP]
    if matched:
        blocks.append(
            "conflation: headline %.4f labelled "
            "%s matches %s (%s) within %.2f but "
            "measured %s is %.4f: the advertised "
            "quantity is not the measured one"
            % (headline, label,
               ", ".join(matched),
               ", ".join(
                   "%.4f" % pooled[key]
                   for key in matched),
               MAX_CLAIM_GAP, promised, measured))
    else:
        blocks.append(
            "headline %.4f labelled %s against "
            "measured %s %.4f: gap %.4f over "
            "%.2f"
            % (headline, label, promised, measured,
               headline - measured, MAX_CLAIM_GAP))


def audit_run(run):
    """Score one run and return the receipt.

    Verdict is BLOCK when any block fires, else
    REVIEW when any review fires, else READY.
    Blocks and reviews are plain strings naming
    the quantities and counts behind them, so a
    reader can re-check every line against the
    supplied records.
    """
    run = _as_run(run)
    pooled = _stats(run)
    blocks = []
    reviews = []

    # Coverage. Each missing shape is its own
    # review, because each leaves a different
    # quantity unmeasured or pooled over a
    # denominator that does not support it.
    if pooled["tasks"] < MIN_TASKS:
        reviews.append(
            "%d tasks, below %d: rates over this "
            "pool move by whole tasks"
            % (pooled["tasks"], MIN_TASKS))
    if pooled["labeled_page_hits"] == 0:
        reviews.append(
            "no labeled page hits: view-capture "
            "and view-miss rates are undefined, "
            "not zero; evidence coverage is "
            "untested")
    elif pooled["labeled_page_hits"] < (
            MIN_LABELED_PAGE_HITS):
        reviews.append(
            "%d labeled page hits, below %d: "
            "the view-miss rate rests on too "
            "few labeled views"
            % (pooled["labeled_page_hits"],
               MIN_LABELED_PAGE_HITS))
    unlabeled = pooled["view_unlabeled_share"]
    if unlabeled is not None and unlabeled > (
            MAX_VIEW_UNLABELED_REVIEW):
        reviews.append(
            "view ground truth missing on %.4f "
            "of page hits (%d of %d): coverage "
            "is signed only where it was "
            "labeled"
            % (unlabeled,
               pooled["unlabeled_page_hits"],
               pooled["page_hits"]))
    if pooled["perturbation_trials"] == 0:
        reviews.append(
            "no formatting-perturbation trials: "
            "exact-match brittleness is "
            "unmeasured, and an unperturbed EM "
            "rate cannot stand in for it")
    elif pooled["perturbation_trials"] < (
            MIN_PERTURBATION_TRIALS):
        reviews.append(
            "%d perturbation trials, below %d"
            % (pooled["perturbation_trials"],
               MIN_PERTURBATION_TRIALS))
    if pooled["em_labeled_records"] == 0:
        reviews.append(
            "exact match never scored: EM rate, "
            "judge rescue, and the EM-versus-"
            "judge gap are unmeasured")
    if pooled["reference_unlabeled_tasks"]:
        reviews.append(
            "reference count unknown for %d of "
            "%d tasks: single-reference share "
            "covers labeled tasks only"
            % (pooled["reference_unlabeled_tasks"],
               pooled["tasks"]))
    if pooled["reference_inconsistent_tasks"]:
        reviews.append(
            "reference count disagrees across "
            "records for tasks %s: one task, "
            "one reference set"
            % (", ".join(
                pooled[
                    "reference_inconsistent_tasks"
                ][:10]),))
    for pair in pooled["flip_untestable_pairs"]:
        reviews.append(
            "harness pair %s / %s untestable "
            "for ranking flips: %s"
            % (pair["harness_a"], pair["harness_b"],
               pair["reason"]))

    # Discovery and coverage bars. Page-hit and
    # view-miss carry separate bars because
    # they are separate failures: never reaching
    # the page is a discovery failure, reaching
    # it and missing the view is the failure
    # this receipt exists to name.
    page_hit = pooled["page_hit_rate"]
    if page_hit is not None and page_hit < (
            MIN_PAGE_HIT_BLOCK):
        blocks.append(
            "page-hit rate %.4f below %.2f "
            "(%d of %d records): the gold page "
            "is usually never reached"
            % (page_hit, MIN_PAGE_HIT_BLOCK,
               pooled["page_hits"],
               pooled["records"]))
    elif page_hit is not None and page_hit < (
            MIN_PAGE_HIT_REVIEW):
        reviews.append(
            "page-hit rate %.4f below %.2f"
            % (page_hit, MIN_PAGE_HIT_REVIEW))
    view_miss = pooled["view_miss_rate"]
    if view_miss is not None and view_miss > (
            MAX_VIEW_MISS_BLOCK):
        blocks.append(
            "view-miss rate %.4f over %.2f "
            "(%d of %d labeled page hits): the "
            "agent finds the page and misses "
            "the evidence view"
            % (view_miss, MAX_VIEW_MISS_BLOCK,
               pooled["view_missed"],
               pooled["labeled_page_hits"]))
    elif view_miss is not None and view_miss > (
            MAX_VIEW_MISS_REVIEW):
        reviews.append(
            "view-miss rate %.4f over %.2f "
            "(%d of %d labeled page hits)"
            % (view_miss, MAX_VIEW_MISS_REVIEW,
               pooled["view_missed"],
               pooled["labeled_page_hits"]))
    accuracy = pooled["answer_accuracy"]
    if accuracy is not None and accuracy < (
            MIN_ACCURACY_BLOCK):
        blocks.append(
            "answer accuracy %.4f below %.2f: "
            "most answers are wrong"
            % (accuracy, MIN_ACCURACY_BLOCK))
    elif accuracy is not None and accuracy < (
            MIN_ACCURACY_REVIEW):
        reviews.append(
            "answer accuracy %.4f below %.2f"
            % (accuracy, MIN_ACCURACY_REVIEW))
    without_view = pooled[
        "accuracy_given_view_missed"]
    if without_view is not None and without_view > (
            MAX_ACCURACY_WITHOUT_VIEW_BLOCK):
        blocks.append(
            "accuracy given missed view %.4f "
            "over %.2f (%d missed views): "
            "correct answers arrive without "
            "the evidence, so the pool does "
            "not test evidence acquisition"
            % (without_view,
               MAX_ACCURACY_WITHOUT_VIEW_BLOCK,
               pooled["view_missed"]))
    elif without_view is not None and (
            without_view
            > MAX_ACCURACY_WITHOUT_VIEW_REVIEW):
        reviews.append(
            "accuracy given missed view %.4f "
            "over %.2f (%d missed views): "
            "answers are often right without "
            "the evidence view"
            % (without_view,
               MAX_ACCURACY_WITHOUT_VIEW_REVIEW,
               pooled["view_missed"]))
    view_gap = pooled["view_gap"]
    if view_gap is not None and view_gap < (
            MIN_VIEW_GAP_REVIEW):
        reviews.append(
            "captured-minus-missed accuracy "
            "gap %.4f below %.2f: capturing "
            "the view barely changes answers"
            % (view_gap, MIN_VIEW_GAP_REVIEW))

    # Scorer bars: brittleness, single-reference
    # fragility, dead sources, and the EM-judge
    # gap. These audit the measurement, not the
    # agent; a brittle scorer blocks the receipt
    # even when the agent behaved.
    brittleness = pooled["exact_match_brittleness"]
    if brittleness is not None and brittleness > (
            MAX_BRITTLENESS_BLOCK):
        blocks.append(
            "exact-match brittleness %.4f over "
            "%.2f (%d of %d formatting "
            "perturbations flipped EM): EM is "
            "measuring typography, not answers"
            % (brittleness, MAX_BRITTLENESS_BLOCK,
               pooled["perturbation_flips"],
               pooled["perturbation_trials"]))
    elif brittleness is not None and (
            brittleness > MAX_BRITTLENESS_REVIEW):
        reviews.append(
            "exact-match brittleness %.4f over "
            "%.2f (%d of %d perturbations)"
            % (brittleness,
               MAX_BRITTLENESS_REVIEW,
               pooled["perturbation_flips"],
               pooled["perturbation_trials"]))
    single_ref = pooled["single_reference_share"]
    if single_ref is not None and single_ref > (
            MAX_SINGLE_REFERENCE_BLOCK):
        blocks.append(
            "single-reference share %.4f over "
            "%.2f (%d of %d labeled tasks): "
            "one accepted phrasing per task "
            "makes exact match a formatting "
            "lottery"
            % (single_ref,
               MAX_SINGLE_REFERENCE_BLOCK,
               pooled["single_reference_tasks"],
               pooled["reference_labeled_tasks"]))
    elif single_ref is not None and single_ref > (
            MAX_SINGLE_REFERENCE_REVIEW):
        reviews.append(
            "single-reference share %.4f over "
            "%.2f (%d of %d labeled tasks)"
            % (single_ref,
               MAX_SINGLE_REFERENCE_REVIEW,
               pooled["single_reference_tasks"],
               pooled["reference_labeled_tasks"]))
    dead = pooled["dead_source_share"]
    if dead is not None and dead > (
            MAX_DEAD_SOURCE_BLOCK):
        blocks.append(
            "dead-source share %.4f over %.2f "
            "(%d of %d labeled sources): the "
            "pool is shrinking under the agent"
            % (dead, MAX_DEAD_SOURCE_BLOCK,
               pooled["dead_sources"],
               pooled["source_labeled_records"]))
    elif dead is not None and dead > (
            MAX_DEAD_SOURCE_REVIEW):
        reviews.append(
            "dead-source share %.4f over %.2f "
            "(%d of %d labeled sources)"
            % (dead, MAX_DEAD_SOURCE_REVIEW,
               pooled["dead_sources"],
               pooled["source_labeled_records"]))
    em_gap = pooled["em_judge_gap"]
    if em_gap is not None and em_gap > (
            MAX_EM_JUDGE_GAP_REVIEW):
        reviews.append(
            "judged-minus-EM gap %.4f over "
            "%.2f (judge rescue %.4f of "
            "correct answers): the two scorers "
            "tell different stories"
            % (em_gap, MAX_EM_JUDGE_GAP_REVIEW,
               pooled["judge_rescue_rate"] or 0.0))

    # Ranking flips. An accuracy-versus-coverage
    # flip blocks: whichever harness a headline
    # crowns, the other quantity crowns the
    # other harness. An EM-versus-judged flip
    # reviews: the scorer choice, not the
    # harness, is doing the crowning.
    for flip in pooled["harness_flips"]:
        blocks.append(
            "harness ranking flip: %s beats %s "
            "on one quantity and loses on the "
            "other (accuracy %.4f against "
            "%.4f, view capture %.4f against "
            "%.4f): no single headline ranking "
            "survives both quantities"
            % (flip["harness_a"], flip["harness_b"],
               flip["answer_accuracy_a"],
               flip["answer_accuracy_b"],
               flip["view_capture_rate_a"],
               flip["view_capture_rate_b"]))
    for flip in pooled["em_judge_flips"]:
        reviews.append(
            "scorer ranking flip: %s and %s "
            "swap order between exact match "
            "(%.4f against %.4f) and judged "
            "accuracy (%.4f against %.4f)"
            % (flip["harness_a"], flip["harness_b"],
               flip["exact_match_rate_a"],
               flip["exact_match_rate_b"],
               flip["answer_accuracy_a"],
               flip["answer_accuracy_b"]))

    _claim_checks(
        blocks, reviews, run.claimed, pooled)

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
        "pooled": pooled,
        "by_record": [
            _record_facts(r) for r in run.records],
        "blocks": blocks,
        "reviews": reviews,
        "prior_art": PRIOR_ART_REGISTRY,
    }


def _pool_signature(run):
    return (
        tuple(sorted(set(
            r.task_id for r in run.records))),
        tuple(sorted(set(
            r.harness_id for r in run.records))),
    )


def _pool_mismatches(run, base):
    reasons = []
    mine_tasks = sorted(set(
        r.task_id for r in run.records))
    base_tasks = sorted(set(
        r.task_id for r in base.records))
    if mine_tasks != base_tasks:
        reasons.append("task set differs")
    mine_harnesses = sorted(set(
        r.harness_id for r in run.records))
    base_harnesses = sorted(set(
        r.harness_id for r in base.records))
    if mine_harnesses != base_harnesses:
        reasons.append(
            "harness set differs (%s against %s)"
            % (", ".join(mine_harnesses),
               ", ".join(base_harnesses)))
    return reasons


def compare_runs(runs, baseline=None):
    """Delta each run against a baseline run.

    Deltas are withheld when the pools do not
    match on task set and harness set: a
    view-miss rate over one pool minus a
    view-miss rate over another is a pool
    difference wearing a coverage costume.
    """
    runs = [_as_run(r) for r in runs]
    if not runs:
        return []
    base = _as_run(baseline) if baseline is not None \
        else runs[0]
    base_receipt = audit_run(base)
    base_sig = _pool_signature(base)
    out = []
    for run in runs:
        receipt = audit_run(run)
        entry = {
            "name": run.name,
            "verdict": receipt["verdict"],
            "baseline": base.name,
            "pool_match": (
                _pool_signature(run) == base_sig),
            "pool_mismatches": _pool_mismatches(
                run, base),
            "deltas": None,
        }
        if entry["pool_match"]:
            deltas = {}
            for key in (
                    "page_hit_rate",
                    "view_miss_rate",
                    "answer_accuracy",
                    "exact_match_rate",
                    "exact_match_brittleness",
                    "single_reference_share",
                    "dead_source_share"):
                mine = receipt["pooled"][key]
                theirs = base_receipt["pooled"][key]
                if mine is None or theirs is None:
                    deltas[key] = None
                else:
                    deltas[key] = mine - theirs
            entry["deltas"] = deltas
        out.append(entry)
    return out


def rank_by_view_coverage(runs=None):
    """Rank runs by view coverage, worst last.

    Order is view-miss rate ascending, then
    page-hit rate descending, then answer
    accuracy descending, so an agent that finds
    pages and misses views cannot outrank one
    that inspects the evidence. Unmeasured
    quantities sort as worst on that axis,
    because untested is not covered.
    """
    if runs is None:
        runs = reference_arms()
    receipts = [audit_run(r) for r in runs]

    def key(receipt):
        pooled = receipt["pooled"]
        view_miss = pooled["view_miss_rate"]
        page_hit = pooled["page_hit_rate"]
        accuracy = pooled["answer_accuracy"]
        return (
            1.0 if view_miss is None else view_miss,
            -(0.0 if page_hit is None else page_hit),
            -(0.0 if accuracy is None else accuracy),
            receipt["name"],
        )

    receipts.sort(key=key)
    return receipts


def _group(count, page, view, correct, em,
           pert_trials=0, pert_flips=0):
    """One block of identical synthetic records.

    pert_flips of the pert_trials formatting
    perturbations flip exact match; the rest
    survive. Groups are listed per arm so every
    rate can be checked by hand from the counts.
    """
    return (count, page, view, correct, em,
            pert_trials, pert_flips)


def _arm_records(harness_id, groups,
                 single_reference_tasks=16,
                 dead_tasks=0):
    """Expand groups into records task-01 upward.

    The first single_reference_tasks tasks carry
    one accepted reference, the rest carry
    three, so single-reference share is a round
    count over tasks. The last dead_tasks tasks
    have a dead source; every other source is
    labeled alive. Task numbering restarts per
    harness, so two harnesses built from the
    same task count share a task set and the
    same per-task reference counts.
    """
    specs = []
    for (count, page, view, correct, em,
            trials, flips) in groups:
        perturbations = (
            (False,) * flips
            + (True,) * (trials - flips))
        specs.extend(
            [(page, view, correct, em,
              perturbations)] * count)
    total = len(specs)
    records = []
    for index, spec in enumerate(specs):
        page, view, correct, em, perturbations = spec
        records.append(SearchRecord(
            "task-%02d" % (index + 1),
            harness_id,
            page, view, correct, em,
            perturbations,
            reference_count=(
                1 if index < single_reference_tasks
                else 3),
            source_alive=(
                index < total - dead_tasks)))
    return records


# The clean shape, reused by several arms so
# each arm changes one thing: 38 of 40 pages
# found, 36 of 38 labeled hits capture the
# view, 34 of 36 captured answers correct,
# neither missed view answered, 32 exact
# matches with 2 judge rescues, 64 perturbation
# trials with 2 flips.
_CLEAN_GROUPS = [
    _group(30, True, True, True, True, 2, 0),
    _group(2, True, True, True, True, 2, 1),
    _group(2, True, True, True, False),
    _group(2, True, True, False, False),
    _group(2, True, False, False, False),
    _group(2, False, False, False, False),
]


def reference_arms():
    """Deterministic synthetic arms, round counts.

    Every arm runs 40 tasks on one harness
    unless the arm is about harness ranking
    (two harnesses over the same 40 tasks) or
    pool size (8 tasks). Labelled synthetic;
    not measurements.
    """
    arms = []

    # Clean: page-hit 0.95, view-miss 2/38,
    # accuracy 0.85, EM 0.80, brittleness 2/64,
    # single-reference 16/40. Honest claims.
    arms.append(SearchRun(
        "clean_ready",
        _arm_records("harness-a", _CLEAN_GROUPS),
        claimed={
            "page_hit_rate": 0.95,
            "view_miss_rate": 0.05,
            "answer_accuracy": 0.85,
            "headline": 0.85,
            "headline_label": "accuracy",
        },
        synthetic=True))

    # View-miss heavy: the page is found 38 of
    # 40 times but the view is captured only 19
    # of 38. View-miss 0.50 blocks while the
    # page-hit headline still looks fine.
    arms.append(SearchRun(
        "view_miss_heavy",
        _arm_records("harness-a", [
            _group(18, True, True, True, True, 2, 0),
            _group(1, True, True, False, False),
            _group(4, True, False, True, True, 2, 1),
            _group(15, True, False, False, False),
            _group(2, False, False, False, False),
        ]),
        synthetic=True))

    # Harness flip: harness-a answers better
    # (34/40 against 32/40) while capturing far
    # fewer views (24/40 against 36/38). The
    # accuracy ranking and the coverage ranking
    # crown different harnesses.
    arms.append(SearchRun(
        "harness_flip",
        _arm_records("harness-a", [
            _group(23, True, True, True, True, 2, 0),
            _group(1, True, True, False, False),
            _group(9, True, False, True, True, 2, 0),
            _group(2, True, False, True, False),
            _group(5, True, False, False, False),
        ]) + _arm_records("harness-b", [
            _group(30, True, True, True, True, 2, 0),
            _group(2, True, True, True, False),
            _group(4, True, True, False, False),
            _group(2, True, False, False, False),
            _group(2, False, False, False, False),
        ]),
        synthetic=True))

    # Brittle exact match: clean coverage and
    # accuracy, but 54 of 68 formatting
    # perturbations flip EM. The scorer, not
    # the agent, fails this receipt.
    arms.append(SearchRun(
        "brittle_exact_match",
        _arm_records("harness-a", [
            _group(27, True, True, True, True, 2, 2),
            _group(7, True, True, True, True, 2, 0),
            _group(1, True, True, True, False),
            _group(1, True, True, False, False),
            _group(1, True, False, True, False),
            _group(1, True, False, False, False),
            _group(2, False, False, False, False),
        ]),
        synthetic=True))

    # Single-reference fragile: the clean shape
    # with 38 of 40 tasks carrying one accepted
    # reference. Coverage is fine; the EM
    # denominator is the fragility.
    arms.append(SearchRun(
        "single_reference_fragile",
        _arm_records(
            "harness-a", _CLEAN_GROUPS,
            single_reference_tasks=38),
        synthetic=True))

    # Inflated claim: the clean shape, but the
    # headline advertises the 0.95 page-hit
    # rate as accuracy. Measured accuracy is
    # 0.85; conflation, by name.
    arms.append(SearchRun(
        "inflated_claim",
        _arm_records("harness-a", _CLEAN_GROUPS),
        claimed={
            "headline": 0.95,
            "headline_label": "accuracy",
        },
        synthetic=True))

    # Small pool: perfect numbers over 8 tasks.
    # Coverage holds the verdict at REVIEW.
    arms.append(SearchRun(
        "small_pool",
        _arm_records(
            "harness-a",
            [_group(8, True, True, True, True, 2, 0)],
            single_reference_tasks=2),
        synthetic=True))

    # Page never found: 4 of 40 pages reached.
    # Discovery fails first; the view rates
    # rest on 4 labeled hits and cannot rescue
    # the receipt.
    arms.append(SearchRun(
        "page_never_found",
        _arm_records("harness-a", [
            _group(3, True, True, True, True, 2, 0),
            _group(1, True, False, False, False),
            _group(1, False, False, True, True, 2, 0),
            _group(1, False, False, True, False),
            _group(34, False, False, False, False),
        ]),
        synthetic=True))

    return arms
