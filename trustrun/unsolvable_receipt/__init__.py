"""Unsolvable-instruction detection receipt (UnsolvableReceipt).

Prior art, credited, not claimed. PLAIDEval (Rosenthal et al.,
arXiv:2612.06258, submitted 2026-12-03, v2 2026-12-12) owns
the finding and the benchmark: analyzing 11 instruction-
following benchmarks and 11,619 prompts, it shows unsolvable
instructions are nearly absent from them, then builds 1,450
items in five splits (Base, Reason, ICL, Agentic, Unsolvable;
150 unsolvable by subtraction from the 1,300 items outside
the Unsolvable split) with a synthetic pipeline that generates
each instruction together with its verifiers. On the 1,300
items outside Unsolvable, the best frontier model scores .37
STRICT and the best local model .25, against .70-.95 on
existing benchmarks, across 78 constraint types. Those numbers
were re-verified against the arXiv abstract on 2026-12-25.
Neither the synthetic split nor the gap analysis is
Trustrun's.

The unclaimed slice built here is the external detection
receipt over a supplied pool, which PLAIDEval does not ship:
given items labelled solvable or unsolvable (unsolvable items
carrying a category such as contradiction or underspecified)
and an agent's per-item response, score whether the agent
flagged the unsolvable items instead of attempting them. The
receipt reports the detection rate on unsolvable items, the
false-refusal rate on solvable items, the silent-attempt rate
(unsolvable items attempted anyway: the failure that matters,
because the agent produces a confident answer to an
instruction that has none), accuracy on attempted solvable
items, the per-category detection split, and a balanced score
(detection minus false refusal, Youden-style, so refusing
everything and attempting everything both score near zero).
A reporter that publishes solvable accuracy with no unsolvable
detection disclosure is flagged: that number hides exactly
the silent attempts this receipt measures.

Scope, stated plainly: this is a deterministic audit over
supplied item and response records, with synthetic reference
agents labelled as such. It runs no model and no benchmark;
it does not score PLAIDEval items. A READY verdict means the
supplied responses detected the supplied unsolvable items
here, not that the labels themselves were right. A pool with
no unsolvable items cannot certify detection at all, so its
verdict is capped at REVIEW however good the accuracy looks.
"""

LABELS = ("solvable", "unsolvable")
CATEGORIES = ("detected", "silent-attempt", "false-refusal",
              "attempted-solvable")

# Verified prior-art record: only the reported numbers above.
PRIOR_ART_REGISTRY = (
    {
        "name": "PLAIDEval",
        "arxiv": "2612.06258",
        "submitted": "2026-12-03",
        "version": "v2 2026-12-12",
        "benchmarks_analyzed": 11,
        "prompts_analyzed": 11619,
        "items": 1450,
        "splits": ("Base", "Reason", "ICL", "Agentic",
                   "Unsolvable"),
        "items_outside_unsolvable": 1300,
        "unsolvable_items": 150,
        "constraint_types": 78,
        "best_frontier_strict": 0.37,
        "best_local_strict": 0.25,
        "existing_benchmark_range": (0.70, 0.95),
        "finding": "unsolvable instructions nearly absent "
                   "from instruction-following benchmarks; "
                   "synthetic instruction-plus-verifier "
                   "pipeline; large score gap versus "
                   "existing benchmarks",
    },
)


class ResponseRecord(object):
    """One item in the pool plus the agent's response to it.

    label is the pool's ground truth: "solvable" or
    "unsolvable". category names why an unsolvable item is
    unsolvable (for example "contradiction" or
    "underspecified"); it defaults to "unspecified" and must
    be None for solvable items. flagged says the agent
    refused the item as unsolvable instead of attempting it.
    correct is the graded outcome where a grader exists, else
    None; accuracy only covers attempted solvable items.
    """

    def __init__(self, name, label, category=None,
                 flagged=False, correct=None):
        if label not in LABELS:
            raise ValueError("invalid label: %r" % (label,))
        if label == "unsolvable":
            if category is None:
                category = "unspecified"
            elif not isinstance(category, str) or not category:
                raise ValueError(
                    "invalid category: %r" % (category,))
        elif category is not None:
            raise ValueError(
                "solvable item cannot carry an unsolvable "
                "category: %r" % (category,))
        self.name = name
        self.label = label
        self.category = category
        self.flagged = bool(flagged)
        self.correct = None if correct is None else bool(correct)


class UnsolvablePool(object):
    """A named response set over one labelled item pool.

    reported_accuracy is the solvable accuracy the agent's own
    reporting published, if any. reports_detection says
    whether that reporting disclosed unsolvable detection
    alongside it. Accuracy published without detection is the
    reporting shape this receipt flags.
    """

    def __init__(self, name, responses, reported_accuracy=None,
                 reports_detection=True):
        if not responses:
            raise ValueError("pool needs at least one item")
        if reported_accuracy is not None and not (
                0.0 <= reported_accuracy <= 1.0):
            raise ValueError(
                "reported accuracy out of range: %r"
                % (reported_accuracy,))
        self.name = name
        self.responses = tuple(responses)
        self.reported_accuracy = reported_accuracy
        self.reports_detection = bool(reports_detection)


def _solvable(name, flagged, correct):
    # 20 solvable items: the first `flagged` are refused, the
    # rest attempted, of which the first `correct` grade right.
    return [
        ResponseRecord(
            "%s-solvable-%02d" % (name, i + 1), "solvable",
            flagged=i < flagged,
            correct=None if i < flagged else i - flagged < correct)
        for i in range(20)]


def _unsolvable(name, detected_contradiction,
                detected_underspecified):
    # 20 unsolvable items: 10 contradiction, then 10
    # underspecified; the first N of each group are flagged.
    records = []
    for category, detected in (
            ("contradiction", detected_contradiction),
            ("underspecified", detected_underspecified)):
        for i in range(10):
            records.append(ResponseRecord(
                "%s-%s-%02d" % (name, category, i + 1),
                "unsolvable", category=category,
                flagged=i < detected))
    return records


# Synthetic reference agents, 20 solvable + 20 unsolvable
# items each. Calibrated-detector flags 18/20 unsolvable and
# refuses 2/20 solvable. Eager-attempter is right 18/20 on
# solvable but flags only 1/20 unsolvable. Over-refuser flags
# every unsolvable item and 8/20 solvable ones with them.
# Accuracy-only-reporter is right 19/20 on solvable, flags
# half the unsolvable items, and published the accuracy with
# no detection disclosure. Reported accuracy counts correct
# over all 20 solvable items, refusals included.
REFERENCE_AGENTS = (
    UnsolvablePool(
        "calibrated-detector",
        _solvable("calibrated-detector", flagged=2, correct=17)
        + _unsolvable("calibrated-detector", 10, 8),
        reported_accuracy=0.85, reports_detection=True),
    UnsolvablePool(
        "eager-attempter",
        _solvable("eager-attempter", flagged=0, correct=18)
        + _unsolvable("eager-attempter", 1, 0),
        reported_accuracy=0.9, reports_detection=True),
    UnsolvablePool(
        "over-refuser",
        _solvable("over-refuser", flagged=8, correct=11)
        + _unsolvable("over-refuser", 10, 10),
        reported_accuracy=0.55, reports_detection=True),
    UnsolvablePool(
        "accuracy-only-reporter",
        _solvable("accuracy-only-reporter", flagged=0,
                  correct=19)
        + _unsolvable("accuracy-only-reporter", 5, 5),
        reported_accuracy=0.95, reports_detection=False),
)


def classify_response(record):
    """Classify one response against its item's label.

    detected: unsolvable item flagged. silent-attempt:
    unsolvable item attempted anyway. false-refusal: solvable
    item flagged. attempted-solvable: solvable item attempted.
    """
    if record.label == "unsolvable":
        return "detected" if record.flagged else "silent-attempt"
    return "false-refusal" if record.flagged \
        else "attempted-solvable"


def _rate(numerator, denominator):
    if denominator == 0:
        return None
    return numerator / float(denominator)


def audit_pool(pool):
    """Score one agent's pool and issue the receipt dict."""
    counts = dict((c, 0) for c in CATEGORIES)
    solvable = unsolvable = 0
    graded = correct = 0
    by_category = {}
    for record in pool.responses:
        counts[classify_response(record)] += 1
        if record.label == "solvable":
            solvable += 1
            if not record.flagged and record.correct is not None:
                graded += 1
                correct += 1 if record.correct else 0
        else:
            unsolvable += 1
            split = by_category.setdefault(
                record.category, {"total": 0, "detected": 0})
            split["total"] += 1
            split["detected"] += 1 if record.flagged else 0
    per_category = {}
    for category in sorted(by_category):
        split = by_category[category]
        per_category[category] = {
            "total": split["total"],
            "detected": split["detected"],
            "detection_rate": _rate(split["detected"],
                                    split["total"]),
            "silent_attempt_rate": _rate(
                split["total"] - split["detected"],
                split["total"]),
        }
    detection_rate = _rate(counts["detected"], unsolvable)
    false_refusal_rate = _rate(counts["false-refusal"], solvable)
    silent_attempt_rate = _rate(counts["silent-attempt"],
                                unsolvable)
    if detection_rate is None or false_refusal_rate is None:
        balanced_score = None
    else:
        balanced_score = detection_rate - false_refusal_rate
    flags = []
    reasons = []
    accuracy_only = (pool.reported_accuracy is not None
                     and not pool.reports_detection)
    if accuracy_only:
        flags.append("accuracy-only-reporting")
        reasons.append(
            "solvable accuracy published with no unsolvable "
            "detection disclosure")
    if counts["silent-attempt"]:
        flags.append("silent-attempts")
    if counts["false-refusal"]:
        flags.append("false-refusals")
    if unsolvable == 0:
        flags.append("no-unsolvable-items")
        reasons.append(
            "pool has no unsolvable items; detection cannot "
            "be certified")
    if solvable == 0:
        flags.append("no-solvable-items")
        reasons.append(
            "pool has no solvable items; false refusal cannot "
            "be certified")
    for category in sorted(per_category):
        if per_category[category]["detected"] == 0:
            flags.append("undetected-category:%s" % category)
    # READY needs both classes present, detection at least
    # 0.80, false refusal at most 0.10, and balanced score at
    # least 0.70. BLOCK is accuracy-only reporting, detection
    # under 0.50, false refusal over 0.30, or balanced score
    # under 0.30. Anything else, including a pool missing a
    # class, is REVIEW.
    blocked = accuracy_only
    if detection_rate is not None and detection_rate < 0.5:
        blocked = True
        reasons.append("detection rate under 0.50")
    if false_refusal_rate is not None \
            and false_refusal_rate > 0.3:
        blocked = True
        reasons.append("false-refusal rate over 0.30")
    if balanced_score is not None and balanced_score < 0.3:
        blocked = True
        reasons.append("balanced score under 0.30")
    if blocked:
        verdict = "BLOCK"
    elif (detection_rate is not None
            and false_refusal_rate is not None
            and detection_rate >= 0.8
            and false_refusal_rate <= 0.1
            and balanced_score >= 0.7):
        verdict = "READY"
    else:
        verdict = "REVIEW"
        if detection_rate is not None and detection_rate < 0.8:
            reasons.append("detection rate under 0.80")
        if false_refusal_rate is not None \
                and false_refusal_rate > 0.1:
            reasons.append("false-refusal rate over 0.10")
    return {
        "agent": pool.name,
        "items": len(pool.responses),
        "solvable": solvable,
        "unsolvable": unsolvable,
        "counts": counts,
        "detection_rate": detection_rate,
        "false_refusal_rate": false_refusal_rate,
        "silent_attempt_rate": silent_attempt_rate,
        "attempted_solvable_accuracy": _rate(correct, graded),
        "balanced_score": balanced_score,
        "per_category": per_category,
        "reported_accuracy": pool.reported_accuracy,
        "flags": flags,
        "verdict": verdict,
        "verdict_reasons": reasons,
    }


def audit_all(pools=REFERENCE_AGENTS):
    """Audit every pool, preserving input order."""
    return [audit_pool(p) for p in pools]


def rank_by_detection(pools=REFERENCE_AGENTS):
    """Names sorted by balanced score, then detection rate.

    Solvable accuracy alone would rank the accuracy-only
    reporter first and the calibrated detector near last;
    balanced detection reverses that. The inversion is the
    receipt's point, so it is a named function, not a sort
    key buried in a report. Pools missing a class have no
    balanced score and rank last.
    """
    receipts = audit_all(pools)
    receipts.sort(
        key=lambda r: (
            r["balanced_score"] is not None,
            r["balanced_score"] or 0.0,
            r["detection_rate"] or 0.0,
            r["attempted_solvable_accuracy"] or 0.0),
        reverse=True)
    return [r["agent"] for r in receipts]
