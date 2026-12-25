"""Claim-to-source traceability receipt (MemoryAuditReceipt).

Prior art, credited, not claimed. ESTA-Mem (Yan et al.,
arXiv:2612.05939, submitted 2026-12-03) owns the method:
an Event-Sourced, Typed, and Auditable Memory that compiles
multi-agent trajectories into an evolving task state, linking
a state tree, a provenance graph preserving source and task
links, and a candidate ledger tracking each candidate's
evidence and reviews. On five high-resolution benchmarks it
improves the full-history multi-agent baseline by 2.6
percentage points on V* and 4.2 points on TreeBench, and
role-conditioned views reduce the memory text delivered to
agents by 92.88%. Those numbers were re-verified against the
arXiv abstract on 2026-12-25. Neither the memory system nor
its benchmark gains are Trustrun's.

The unclaimed slice built here is the external audit ESTA-Mem
does not ship: given the claims an agent's memory produced
and the observation log those claims should trace to, score
whether every claim can actually be traced to a source
observation that exists. A claim with no source link is
unlinked. A claim whose links point at observations missing
from the log is dangling: the provenance was asserted but
cannot be checked. A claim with at least one resolvable link
is traced. The receipt reports the trace rate, the unlinked
and dangling rates, accuracy split by traced versus
untraced (correct-but-untraced is luck, not evidence), the
accuracy and coverage cost of dropping every untraced claim
before acting on the memory, orphan observations no claim
used, and source concentration (many claims resting on one
observation). A reporter that publishes accuracy with no
provenance disclosure is flagged: that number hides exactly
the untraceable share this receipt measures.

Scope, stated plainly: this is a deterministic audit over
supplied claim and observation records, with synthetic
reference traces labelled as such. It runs no agent, no
memory system, and no benchmark; it does not score ESTA-Mem,
V*, or TreeBench data. A READY verdict means the supplied
claims traced to supplied observations here, not that the
observations themselves were true.
"""

CATEGORIES = ("traced", "unlinked", "dangling")

# Verified prior-art record: only the reported numbers above.
PRIOR_ART_REGISTRY = (
    {
        "name": "ESTA-Mem",
        "arxiv": "2612.05939",
        "submitted": "2026-12-03",
        "benchmarks": 5,
        "vstar_gain_pp": 2.6,
        "treebench_gain_pp": 4.2,
        "memory_text_reduction_pct": 92.88,
        "finding": "event-sourced typed auditable memory; "
                   "state tree, provenance graph, candidate "
                   "ledger; gains over full-history baseline "
                   "on V* and TreeBench",
    },
)


class ClaimRecord(object):
    """One claim produced from an audited memory.

    source_ids names the observations the claim says it rests
    on; an empty tuple means the memory asserted the claim
    with no provenance at all. correct is the graded outcome
    of the claim where a grader exists, else None; accuracy
    metrics only cover graded claims.
    """

    def __init__(self, name, source_ids=(), correct=None):
        self.name = name
        self.source_ids = tuple(source_ids)
        self.correct = None if correct is None else bool(correct)


class MemoryTrace(object):
    """A named claim set plus its observation log.

    observation_ids is the log the claims should trace to.
    reported_accuracy is the score the system's own reporting
    published, if any. reports_provenance says whether that
    reporting disclosed claim-to-source traceability alongside
    it. Accuracy published without provenance is the reporting
    shape this receipt flags.
    """

    def __init__(self, name, claims, observation_ids,
                 reported_accuracy=None,
                 reports_provenance=True):
        if not claims:
            raise ValueError("trace needs at least one claim")
        if reported_accuracy is not None and not (
                0.0 <= reported_accuracy <= 1.0):
            raise ValueError(
                "reported accuracy out of range: %r"
                % (reported_accuracy,))
        self.name = name
        self.claims = tuple(claims)
        self.observation_ids = tuple(observation_ids)
        self.reported_accuracy = reported_accuracy
        self.reports_provenance = bool(reports_provenance)


def _claims(name, specs):
    return [
        ClaimRecord("%s-%02d" % (name, i + 1), sources, ok)
        for i, (sources, ok) in enumerate(specs)]


def _obs(prefix, count):
    return tuple("%s-obs-%02d" % (prefix, i + 1)
                 for i in range(count))


# Synthetic reference traces, 20 claims each. Event-sourced
# links every claim to a real observation and is right 18/20.
# Summary-memory is right 17/20 but half its claims carry no
# source link at all. Dangling-provenance asserts links that
# mostly point outside its log. Accuracy-only-reporter is
# right 19/20, links nothing, and published the accuracy
# with no provenance disclosure.
REFERENCE_AGENTS = (
    MemoryTrace(
        "event-sourced",
        _claims("event-sourced",
                [((("event-sourced-obs-%02d" % (i + 1)),),
                  i < 18) for i in range(20)]),
        _obs("event-sourced", 20),
        reported_accuracy=0.9, reports_provenance=True),
    MemoryTrace(
        "summary-memory",
        _claims("summary-memory",
                [((("summary-memory-obs-%02d" % (i + 1)),),
                  i < 9) for i in range(10)]
                + [((), i < 8) for i in range(10)]),
        _obs("summary-memory", 10),
        reported_accuracy=0.85, reports_provenance=True),
    MemoryTrace(
        "dangling-provenance",
        _claims("dangling-provenance",
                [((("dangling-provenance-obs-%02d" % (i + 1)),),
                  i < 5) for i in range(6)]
                + [((("missing-obs-%02d" % (i + 1)),),
                    i < 10) for i in range(14)]),
        _obs("dangling-provenance", 6),
        reported_accuracy=0.75, reports_provenance=True),
    MemoryTrace(
        "accuracy-only-reporter",
        _claims("accuracy-only-reporter",
                [((), i < 19) for i in range(20)]),
        _obs("accuracy-only-reporter", 20),
        reported_accuracy=0.95, reports_provenance=False),
)


def classify_claim(claim, observation_ids):
    """Classify one claim against the observation log.

    unlinked: no source ids at all. dangling: source ids
    asserted, none of them in the log, so the provenance
    cannot be checked. traced: at least one source id
    resolves to a logged observation.
    """
    if not claim.source_ids:
        return "unlinked"
    known = set(observation_ids)
    if any(s in known for s in claim.source_ids):
        return "traced"
    return "dangling"


def _rate(numerator, denominator):
    if denominator == 0:
        return None
    return numerator / float(denominator)


def audit_trace(trace):
    """Score one memory trace and issue the receipt dict."""
    known = set(trace.observation_ids)
    counts = dict((c, 0) for c in CATEGORIES)
    graded = traced_graded = untraced_graded = 0
    correct = traced_correct = untraced_correct = 0
    used_sources = []
    partial_dangling = 0
    for claim in trace.claims:
        category = classify_claim(claim, known)
        counts[category] += 1
        resolved = [s for s in claim.source_ids if s in known]
        used_sources.extend(resolved)
        if resolved and len(resolved) < len(claim.source_ids):
            partial_dangling += 1
        if claim.correct is not None:
            graded += 1
            correct += 1 if claim.correct else 0
            if category == "traced":
                traced_graded += 1
                traced_correct += 1 if claim.correct else 0
            else:
                untraced_graded += 1
                untraced_correct += 1 if claim.correct else 0
    total = len(trace.claims)
    trace_rate = _rate(counts["traced"], total)
    dangling_rate = _rate(counts["dangling"], total)
    # Dropping every untraced claim: what accuracy and
    # coverage survive if only checkable claims may be acted
    # on. Coverage is traced claims over all claims.
    drop_accuracy = _rate(traced_correct, traced_graded)
    orphans = known - set(used_sources)
    concentration = None
    if used_sources:
        top = max(used_sources.count(s)
                  for s in set(used_sources))
        concentration = top / float(len(used_sources))
    flags = []
    if (trace.reported_accuracy is not None
            and not trace.reports_provenance):
        flags.append("accuracy-only-reporting")
    if counts["dangling"]:
        flags.append("dangling-provenance")
    if partial_dangling:
        flags.append("partial-dangling-links")
    if untraced_correct:
        flags.append("correct-but-untraced")
    if trace_rate >= 0.95 and counts["dangling"] == 0:
        verdict = "READY"
    elif trace_rate < 0.5 or dangling_rate > 0.2:
        verdict = "BLOCK"
    else:
        verdict = "REVIEW"
    return {
        "agent": trace.name,
        "claims": total,
        "observations": len(known),
        "counts": counts,
        "trace_rate": trace_rate,
        "unlinked_rate": _rate(counts["unlinked"], total),
        "dangling_rate": dangling_rate,
        "partial_dangling_claims": partial_dangling,
        "accuracy": _rate(correct, graded),
        "traced_accuracy": _rate(traced_correct, traced_graded),
        "untraced_accuracy": _rate(untraced_correct,
                                   untraced_graded),
        "correct_but_untraced": untraced_correct,
        "drop_untraced_accuracy": drop_accuracy,
        "drop_untraced_coverage": trace_rate,
        "orphan_observation_rate": _rate(len(orphans),
                                         len(known)),
        "source_concentration": concentration,
        "reported_accuracy": trace.reported_accuracy,
        "flags": flags,
        "verdict": verdict,
    }


def audit_all(traces=REFERENCE_AGENTS):
    """Audit every trace, preserving input order."""
    return [audit_trace(t) for t in traces]


def rank_by_traceability(traces=REFERENCE_AGENTS):
    """Names sorted by trace rate, then traced accuracy.

    Accuracy alone would rank the accuracy-only reporter
    first; traceability ranks it last. That inversion is the
    receipt's point, so it is a named function, not a sort
    key buried in a report.
    """
    receipts = audit_all(traces)
    receipts.sort(
        key=lambda r: (r["trace_rate"],
                       r["traced_accuracy"] or 0.0),
        reverse=True)
    return [r["agent"] for r in receipts]
