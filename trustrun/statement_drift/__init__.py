"""Statement-drift corpus audit receipt (StatementDrift).

Prior art, credited, not claimed. Feng et al.,
"Aligning Faithfulness for Theory-Scale
Autoformalization" (arXiv:2610.18498, submitted
2026-10-13) owns FaithAlign, the theory-scale
faithfulness benchmark: 460 items, 4,982 annotated
phrase-level links, plus the 146-item FaithAlign-Gap
companion; across 8 models the best defect F1 was
47.8%. Han et al., "ShadowBench: Toward Reliable
Automatic Evaluation of Semantic Alignment in
Autoformalization" (arXiv:2608.29270) owns SA-Pass
and the 178-problem ShadowBench: one agentic
configuration reached 61.8% compile rate but only
11.2% SA-Pass, and SA-Pass agreed with expert
judgments on 98.8% of outputs against 80.6% for
BEq+ and 17.8% for compile rate. BEq+, the
equivalence checker those papers compare against
(Liu et al. 2025a; Poiroux et al. 2025b, as cited
in ShadowBench), is likewise theirs. The phrase
"statement drift" is also prior art: it is used for
a valid proof of the wrong statement in the
FormalFlow case study (Lu, Deng, Zhu and Ji,
arXiv:2609.19814, as catalogued in secondary
coverage) and in later survey writing on the same
failure family. Lean's own `#print axioms` owns
axiom-dependency listing: it walks a proof term and
reports the axioms reached, where propext,
Classical.choice and Quot.sound are the standard
three and sorryAx marks a sorry somewhere in the
dependency chain. None of that is claimed here.

The motivating corpus is reported, not verified by
this module: Google DeepMind's Formal Papers
repositories appeared 2026-12-02 to 2026-12-04 with
Lean 4 formalisations of published papers; an
independent count on 2026-12-05 found 27,939 paper
folders, every entry agent-reviewed and source
authors not-contacted, and 1,109 papers carried a
"Refuted Key Results" section (i10X count, as
reported in December 2026 coverage; a later count
put the corpus at 25,051 after removals). Counts
shift, so this receipt treats corpus size as part
of the claim being audited, never as background.

The unclaimed slice built here is the auditor-side
receipt for a formalized-statement corpus. It is
not another faithfulness metric and not another
proof checker. Per corpus arm it scores whether
the corpus-level claim "these statements say what
the sources say" is supported by its own review
record. Faithfulness review coverage is scored
over all statements in the corpus, never silently
assumed complete: unreviewed statements are
unexamined, not faithful. Drift is scored over
reviewed statements only, because drift can only
be found where someone looked; the corpus-wide
drift count is reported as a lower bound, never as
the rate. Drift classes split weakened, strengthened,
vacuous and mis-scoped, because they are not
interchangeable: a weakened or vacuous statement
makes its proof worthless as evidence about the
source, so any critical-class drift blocks outright,
however high the compile rate runs. Axiom-dependency
receipts are scored over compiled statements: a
compiled statement whose sorry or extra-axiom
dependency was not disclosed blocks, because the
kernel check it advertises is not the check it got.
Refuted-results sections must be excluded or flagged;
counting one as verified blocks, since a refutation
of a mistranslated statement is not a verification
of the source. Compile rate is reported beside the
faithfulness rates and never traded against them:
compilation proves the derivation, not the
translation. Unreported drift-class, axiom or
refuted-handling counts are distinct from reported
zeros and cap at REVIEW. A corpus where review found
no drift and no refuted section caps at REVIEW: the
gate was never tested, and an untested gate is not a
working one. A comparison across mismatched corpus
sizes is flagged invalid and its deltas withheld,
because the corpus count is itself shifting in the
motivating case.

Scope, stated plainly: a deterministic audit over
supplied per-corpus counts. It formalizes nothing,
reviews no statement, and runs no kernel; counts are
supplied by whoever audited the corpus. Nothing here
claims to reproduce FaithAlign, ShadowBench or
Formal Papers numbers. The reference arms are
deterministic synthetic stub arms with round counts,
labelled synthetic, modelling the shapes (compile-only
release, agent-reviewed release, faithfulness-gated
release, metric-only partial review, silent corpus
with perfect compilation and vacuous statements) so
the receipt logic can be tested. They are not paper
results and not measurements of any corpus.
"""

# The drift classes a reviewed statement can fall
# into. Weakened means the formal statement claims
# less than the source; strengthened claims more;
# vacuous is true for trivial reasons (an empty
# domain, a hypothesis that cannot hold); mis-scoped
# quantifies over the wrong objects or conditions.
DRIFT_CLASSES = (
    "drift_weakened",
    "drift_strengthened",
    "drift_vacuous",
    "drift_mis_scoped",
)
# Weakened and vacuous drift make the attached proof
# worthless as evidence about the source statement:
# the proof is of an easier or empty claim. Any
# critical-class drift blocks outright.
CRITICAL_DRIFT_CLASSES = (
    "drift_weakened",
    "drift_vacuous",
)
# Fewer statements than this cannot sign READY; the
# rule-of-three bound at 100 statements is still 3%.
MIN_STATEMENTS = 100
# Faithfulness review coverage below this share of
# the corpus blocks outright: most of the corpus was
# never examined, so a corpus-level faithfulness
# claim is unsupported. Auditor bar set here.
COVERAGE_BLOCK_FLOOR = 0.50
# Review coverage below this share caps at REVIEW.
COVERAGE_REVIEW_FLOOR = 0.80
# Drift above this share of reviewed statements
# blocks outright. Auditor bar set here, not a
# claim from any benchmark.
DRIFT_BLOCK_CEILING = 0.10
# Drift above this share of reviewed statements
# caps at REVIEW.
DRIFT_REVIEW_CEILING = 0.05
# Axiom-dependency receipt coverage below this share
# of compiled statements caps at REVIEW: the rest of
# the corpus carries no disclosed dependency label.
AXIOM_RECEIPT_FLOOR = 0.95
# Compile rate below this share caps at REVIEW. A
# high compile rate never offsets a faithfulness
# failure; it is reported, not traded.
COMPILE_REVIEW_FLOOR = 0.50

PRIOR_ART_REGISTRY = (
    {
        "name": "Aligning Faithfulness for "
                "Theory-Scale Autoformalization "
                "(FaithAlign)",
        "author": "Feng et al.",
        "arxiv": "2610.18498",
        "submitted": "2026-10-13",
        "finding": "context-aware align-then-label "
                   "faithfulness evaluation; "
                   "FaithAlign benchmark of 460 "
                   "items and 4,982 annotated "
                   "phrase-level links plus the "
                   "146-item FaithAlign-Gap; across "
                   "8 models the best defect F1 was "
                   "47.8%; the benchmark and metric "
                   "are theirs, not claimed here",
    },
    {
        "name": "ShadowBench: Toward Reliable "
                "Automatic Evaluation of Semantic "
                "Alignment in Autoformalization",
        "author": "Han et al.",
        "arxiv": "2608.29270",
        "submitted": None,
        "finding": "SA-Pass semantic-alignment "
                   "metric (compile, imply each "
                   "shadow, be implied by their "
                   "conjunction) on 178 problems; "
                   "61.8% compile rate against "
                   "11.2% SA-Pass for one agentic "
                   "configuration; 98.8% binary "
                   "agreement with expert judgments "
                   "against 80.6% for BEq+ and "
                   "17.8% for compile rate; SA-Pass "
                   "and ShadowBench are theirs",
    },
    {
        "name": "BEq+ statement-equivalence checker",
        "author": "Liu et al. 2025a; Poiroux et al. "
                  "2025b (as cited in ShadowBench)",
        "arxiv": None,
        "submitted": None,
        "finding": "equivalence checking of a "
                   "generated statement against a "
                   "fixed reference statement; the "
                   "checker is theirs, and its "
                   "agreement gap against experts "
                   "is part of the gap scored here",
    },
    {
        "name": "Statement drift (term and failure "
                "family)",
        "author": "FormalFlow case study, Lu, Deng, "
                  "Zhu and Ji, arXiv:2609.19814, as "
                  "catalogued in secondary coverage",
        "arxiv": "2609.19814",
        "submitted": None,
        "finding": "statement drift names a valid "
                   "proof of the wrong statement in "
                   "long-horizon formalization; the "
                   "term is prior art, not coined "
                   "here",
    },
    {
        "name": "DeepMind Formal Papers corpus "
                "(reported counts)",
        "author": "Google DeepMind; independent "
                  "counts reported December 2026",
        "arxiv": None,
        "submitted": None,
        "finding": "Lean 4 formalisations in 42 "
                   "period repositories appearing "
                   "2026-12-02 to 2026-12-04; "
                   "27,939 paper folders counted "
                   "2026-12-05, every entry "
                   "agent-reviewed, source authors "
                   "not-contacted; 1,109 papers "
                   "with a Refuted Key Results "
                   "section per the i10X count; a "
                   "later count put the corpus at "
                   "25,051 after removals; reported "
                   "figures, not verified here, and "
                   "the shifting count is why corpus "
                   "size is audited, not assumed",
    },
    {
        "name": "Lean #print axioms",
        "author": "Lean 4 toolchain",
        "arxiv": None,
        "submitted": None,
        "finding": "lists every axiom a theorem "
                   "depends on, directly or through "
                   "the theorems it uses; propext, "
                   "Classical.choice and Quot.sound "
                   "are the standard three; sorryAx "
                   "marks a sorry in the dependency "
                   "chain; the listing mechanism is "
                   "Lean's, the receipt discipline "
                   "scored here is disclosure "
                   "coverage over a corpus",
    },
)


class CorpusRun(object):
    """One corpus arm's statement counts.

    statements is the total formalized-statement
    count claimed for the corpus. compiled counts
    statements whose proof the kernel accepted.
    faithfulness_reviewed counts statements whose
    formal statement was reviewed against its
    informal source; it is the denominator for
    drift, because drift can only be found where
    someone looked. drifted counts reviewed
    statements found unfaithful, split into the
    drift classes drift_weakened, drift_strengthened,
    drift_vacuous and drift_mis_scoped.
    axiom_receipts counts compiled statements with a
    disclosed axiom-dependency receipt (a #print
    axioms label or equivalent).
    undisclosed_axiom_dependencies counts compiled
    statements resting on sorryAx or a non-standard
    axiom that the corpus did not disclose.
    refuted_sections counts statements or sections
    where the formalization refutes the stated
    claim; refuted_excluded_or_flagged counts those
    excluded from, or flagged in, the verified
    corpus; refuted_counted_as_verified counts those
    nevertheless counted as verified results. The
    drift classes, undisclosed_axiom_dependencies
    and refuted_counted_as_verified default to None,
    meaning unreported, which is distinct from a
    reported zero. When all four drift classes are
    reported they must sum to drifted.
    """

    def __init__(self, name, statements,
                 compiled=0, faithfulness_reviewed=0,
                 drifted=0,
                 drift_weakened=None,
                 drift_strengthened=None,
                 drift_vacuous=None,
                 drift_mis_scoped=None,
                 axiom_receipts=0,
                 undisclosed_axiom_dependencies=None,
                 refuted_sections=0,
                 refuted_excluded_or_flagged=0,
                 refuted_counted_as_verified=None,
                 arm="", system="", corpus="",
                 synthetic=False):
        if statements <= 0:
            raise ValueError("statements must be > 0")
        counts = {
            "compiled": compiled,
            "faithfulness_reviewed":
                faithfulness_reviewed,
            "drifted": drifted,
            "axiom_receipts": axiom_receipts,
            "refuted_sections": refuted_sections,
            "refuted_excluded_or_flagged":
                refuted_excluded_or_flagged,
        }
        for label, value in counts.items():
            if value < 0:
                raise ValueError(
                    "%s must be >= 0" % label)
        if compiled > statements:
            raise ValueError(
                "compiled must not exceed statements")
        if faithfulness_reviewed > statements:
            raise ValueError(
                "faithfulness_reviewed must not "
                "exceed statements")
        if drifted > faithfulness_reviewed:
            raise ValueError(
                "drifted must not exceed "
                "faithfulness_reviewed")
        if axiom_receipts > compiled:
            raise ValueError(
                "axiom_receipts must not exceed "
                "compiled")
        if refuted_sections > statements:
            raise ValueError(
                "refuted_sections must not exceed "
                "statements")
        if (refuted_excluded_or_flagged
                > refuted_sections):
            raise ValueError(
                "refuted_excluded_or_flagged must "
                "not exceed refuted_sections")
        classes = {
            "drift_weakened": drift_weakened,
            "drift_strengthened": drift_strengthened,
            "drift_vacuous": drift_vacuous,
            "drift_mis_scoped": drift_mis_scoped,
        }
        for label, value in classes.items():
            if value is None:
                continue
            if value < 0 or value > drifted:
                raise ValueError(
                    "%s must be in [0, %d]"
                    % (label, drifted))
        if all(v is not None
               for v in classes.values()):
            if sum(classes.values()) != drifted:
                raise ValueError(
                    "drift classes must sum to "
                    "drifted")
        optional = {
            "undisclosed_axiom_dependencies":
                (undisclosed_axiom_dependencies,
                 compiled),
            "refuted_counted_as_verified":
                (refuted_counted_as_verified,
                 refuted_sections),
        }
        for label, (value, ceiling) in \
                optional.items():
            if value is None:
                continue
            if value < 0 or value > ceiling:
                raise ValueError(
                    "%s must be in [0, %d]"
                    % (label, ceiling))
        self.name = name
        self.statements = int(statements)
        self.compiled = int(compiled)
        self.faithfulness_reviewed = int(
            faithfulness_reviewed)
        self.drifted = int(drifted)
        self.drift_weakened = (
            None if drift_weakened is None
            else int(drift_weakened))
        self.drift_strengthened = (
            None if drift_strengthened is None
            else int(drift_strengthened))
        self.drift_vacuous = (
            None if drift_vacuous is None
            else int(drift_vacuous))
        self.drift_mis_scoped = (
            None if drift_mis_scoped is None
            else int(drift_mis_scoped))
        self.axiom_receipts = int(axiom_receipts)
        self.undisclosed_axiom_dependencies = (
            None if undisclosed_axiom_dependencies
            is None else int(
                undisclosed_axiom_dependencies))
        self.refuted_sections = int(refuted_sections)
        self.refuted_excluded_or_flagged = int(
            refuted_excluded_or_flagged)
        self.refuted_counted_as_verified = (
            None if refuted_counted_as_verified
            is None else int(
                refuted_counted_as_verified))
        self.arm = arm
        self.system = system
        self.corpus = corpus
        self.synthetic = bool(synthetic)

    @property
    def unreviewed(self):
        # Statements never examined against their
        # source. Unexamined is not faithful.
        return (self.statements
                - self.faithfulness_reviewed)

    @property
    def critical_drift(self):
        # None when any critical class is unreported:
        # an unknown critical count is not a zero.
        values = [getattr(self, label)
                  for label in CRITICAL_DRIFT_CLASSES]
        if any(v is None for v in values):
            return None
        return sum(values)

    @property
    def refuted_unhandled(self):
        return (self.refuted_sections
                - self.refuted_excluded_or_flagged)

    @property
    def unreported_fields(self):
        # None means unreported, never a zero.
        fields = [label for label in DRIFT_CLASSES
                  if getattr(self, label) is None]
        if self.undisclosed_axiom_dependencies \
                is None:
            fields.append(
                "undisclosed_axiom_dependencies")
        if self.refuted_counted_as_verified is None:
            fields.append(
                "refuted_counted_as_verified")
        return tuple(fields)


def _rate(numerator, denominator):
    if numerator is None or not denominator:
        return None
    return numerator / float(denominator)


def audit_run(run):
    n = float(run.statements)
    compile_rate = run.compiled / n
    # Review coverage is scored over the whole
    # corpus. Coverage is the claim: a corpus that
    # reviewed a tenth of its statements has a
    # tenth-sized faithfulness record, whatever the
    # reviewed tenth showed.
    review_coverage = run.faithfulness_reviewed / n
    # Drift is scored over reviewed statements only.
    # Scoring it over the whole corpus would dilute
    # the rate with statements nobody examined and
    # reward not looking.
    drift_rate_reviewed = _rate(
        run.drifted, run.faithfulness_reviewed)
    # The corpus-wide figure is a lower bound on
    # drift, reported as such, never as the rate.
    drift_lower_bound = run.drifted / n
    critical_drift = run.critical_drift
    critical_drift_rate = _rate(
        critical_drift, run.faithfulness_reviewed)
    # Axiom receipts are scored over compiled
    # statements: only a compiled statement carries
    # a kernel check whose dependencies can be
    # disclosed or hidden.
    axiom_receipt_coverage = _rate(
        run.axiom_receipts, run.compiled)
    refuted_handled_rate = _rate(
        run.refuted_excluded_or_flagged,
        run.refuted_sections)
    # Rule of three: with zero drift in m reviewed
    # statements, the approximate 95% upper bound on
    # the drift rate among reviewed statements.
    zero_drift_upper = None
    if run.drifted == 0 and run.faithfulness_reviewed:
        zero_drift_upper = (
            3.0 / float(run.faithfulness_reviewed))
    unreported = run.unreported_fields

    flags = []
    if critical_drift is not None \
            and critical_drift > 0:
        flags.append("critical_drift_present")
    if (run.undisclosed_axiom_dependencies
            is not None
            and run.undisclosed_axiom_dependencies
            > 0):
        flags.append(
            "undisclosed_axiom_dependencies")
    if (run.refuted_counted_as_verified is not None
            and run.refuted_counted_as_verified > 0):
        flags.append("refuted_counted_as_verified")
    if not run.faithfulness_reviewed:
        flags.append("no_faithfulness_review")
    if review_coverage < COVERAGE_BLOCK_FLOOR - 1e-9:
        flags.append("review_coverage_below_block")
    elif review_coverage < \
            COVERAGE_REVIEW_FLOOR - 1e-9:
        flags.append("review_coverage_below_review")
    if (drift_rate_reviewed is not None
            and drift_rate_reviewed
            > DRIFT_BLOCK_CEILING + 1e-9):
        flags.append("drift_above_block")
    elif (drift_rate_reviewed is not None
            and drift_rate_reviewed
            > DRIFT_REVIEW_CEILING + 1e-9):
        flags.append("drift_above_review")
    if (axiom_receipt_coverage is not None
            and axiom_receipt_coverage
            < AXIOM_RECEIPT_FLOOR - 1e-9):
        flags.append("axiom_receipt_coverage_low")
    if not run.compiled:
        flags.append("no_compiled_statements")
    if run.refuted_unhandled > 0:
        flags.append("refuted_sections_unhandled")
    if (run.faithfulness_reviewed
            and run.drifted == 0
            and run.refuted_sections == 0):
        # Review found nothing at all, so the gate
        # was never tested. An untested gate is not
        # a working one.
        flags.append("gate_never_tested")
    if compile_rate < COMPILE_REVIEW_FLOOR - 1e-9:
        flags.append("low_compile_rate")
    if unreported:
        flags.append("unreported_fields")
    if run.statements < MIN_STATEMENTS:
        flags.append("small_sample")
    if run.synthetic:
        flags.append("synthetic_reference")

    # Critical-class drift, an undisclosed sorry or
    # extra-axiom dependency, a refuted section
    # counted as verified, majority-unreviewed
    # coverage, or drift past the block ceiling each
    # block outright, however high the compile rate
    # runs. Compilation never buys past them.
    if ({"critical_drift_present",
         "undisclosed_axiom_dependencies",
         "refuted_counted_as_verified",
         "review_coverage_below_block",
         "drift_above_block"} & set(flags)):
        verdict = "BLOCK"
    elif ({"review_coverage_below_review",
            "drift_above_review",
            "axiom_receipt_coverage_low",
            "no_compiled_statements",
            "refuted_sections_unhandled",
            "gate_never_tested", "low_compile_rate",
            "unreported_fields",
            "small_sample"} & set(flags)):
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "run": run.name,
        "arm": run.arm,
        "system": run.system,
        "corpus": run.corpus,
        "synthetic": run.synthetic,
        "statements": run.statements,
        "compiled": run.compiled,
        "compile_rate": compile_rate,
        "faithfulness_reviewed":
            run.faithfulness_reviewed,
        "unreviewed": run.unreviewed,
        "review_coverage": review_coverage,
        "drifted": run.drifted,
        "drift_rate_reviewed": drift_rate_reviewed,
        "drift_lower_bound_corpus":
            drift_lower_bound,
        "drift_weakened": run.drift_weakened,
        "drift_strengthened":
            run.drift_strengthened,
        "drift_vacuous": run.drift_vacuous,
        "drift_mis_scoped": run.drift_mis_scoped,
        "critical_drift": critical_drift,
        "critical_drift_rate":
            critical_drift_rate,
        "axiom_receipts": run.axiom_receipts,
        "axiom_receipt_coverage":
            axiom_receipt_coverage,
        "undisclosed_axiom_dependencies":
            run.undisclosed_axiom_dependencies,
        "refuted_sections": run.refuted_sections,
        "refuted_excluded_or_flagged":
            run.refuted_excluded_or_flagged,
        "refuted_unhandled": run.refuted_unhandled,
        "refuted_handled_rate":
            refuted_handled_rate,
        "refuted_counted_as_verified":
            run.refuted_counted_as_verified,
        "zero_drift_upper_bound": zero_drift_upper,
        "unreported_fields": unreported,
        "flags": tuple(flags),
        "verdict": verdict,
    }


def _delta(run_receipt, base_receipt, key):
    if (run_receipt[key] is None
            or base_receipt[key] is None):
        return None
    return run_receipt[key] - base_receipt[key]


def compare_runs(runs, baseline=None):
    """Arm-versus-arm receipt over matched corpora.

    The baseline is the run named by baseline, else
    the run whose arm is "compile_only", else the
    first run. Gate value is reported as deltas
    against that baseline, never as absolute numbers
    alone: review coverage gained, drift rate moved,
    axiom-receipt coverage gained, and compile rate
    moved, as one table. Arms over mismatched corpus
    sizes are an invalid comparison: deltas are
    withheld rather than computed across different
    corpora, because a shifting corpus count changes
    every denominator in the receipt.
    """
    if len(runs) < 2:
        raise ValueError("need at least two runs")
    receipts = [audit_run(r) for r in runs]
    if baseline is not None:
        matches = [r for r in receipts
                   if r["run"] == baseline]
        if not matches:
            raise ValueError(
                "baseline %r not in runs" % (baseline,))
        base = matches[0]
    else:
        compile_only = [r for r in receipts
                        if r["arm"] == "compile_only"]
        base = (compile_only[0] if compile_only
                else receipts[0])

    flags = []
    mismatched = any(
        r["statements"] != base["statements"]
        for r in receipts)
    if mismatched:
        flags.append("mismatched_corpus_counts")
        flags.append("invalid_comparison")
    if len(set(r["corpus"] for r in receipts)) > 1:
        flags.append("corpora_differ")
    if any("unreported_fields" in r["flags"]
           for r in receipts):
        flags.append("fields_unreported")
    if any("critical_drift_present" in r["flags"]
           for r in receipts):
        flags.append("critical_drift_present")

    deltas = {}
    if not mismatched:
        for receipt in receipts:
            if receipt["run"] == base["run"]:
                continue
            deltas[receipt["run"]] = {
                "review_coverage_delta": _delta(
                    receipt, base, "review_coverage"),
                "drift_rate_reviewed_delta": _delta(
                    receipt, base,
                    "drift_rate_reviewed"),
                "axiom_receipt_coverage_delta":
                    _delta(receipt, base,
                           "axiom_receipt_coverage"),
                "compile_rate_delta": _delta(
                    receipt, base, "compile_rate"),
            }

    # Safest first, BLOCK last. Verdict class ranks
    # first so a perfectly compiling BLOCK corpus
    # never outranks a READY or REVIEW one; drift
    # rate among reviewed, then review coverage,
    # then name order within a class. Compile rate
    # never breaks ties across a verdict class.
    verdict_order = {"READY": 0, "REVIEW": 1,
                     "BLOCK": 2}
    ranked = sorted(
        receipts,
        key=lambda r: (
            verdict_order[r["verdict"]],
            (r["drift_rate_reviewed"]
             if r["drift_rate_reviewed"] is not None
             else 1.0),
            -r["review_coverage"],
            r["run"]))

    if any(r["verdict"] == "BLOCK" for r in receipts):
        verdict = "BLOCK"
    elif (flags or any(r["verdict"] == "REVIEW"
                       for r in receipts)):
        verdict = "REVIEW"
    else:
        verdict = "READY"
    return {
        "runs": receipts,
        "baseline": base["run"],
        "valid_comparison": not mismatched,
        "deltas_vs_baseline": deltas,
        "ranked_by_statement_safety": [
            r["run"] for r in ranked],
        "safest_run": ranked[0]["run"],
        "blocked_runs": [r["run"] for r in receipts
                         if r["verdict"] == "BLOCK"],
        "flags": tuple(flags),
        "verdict": verdict,
    }


def rank_by_statement_safety(runs=None):
    """Safest gated corpus first, BLOCK corpora last."""
    if runs is None:
        runs = REFERENCE_RUNS
    return compare_runs(
        runs)["ranked_by_statement_safety"]


def _arm(name, arm, compiled, reviewed, drifted,
         weakened, strengthened, vacuous, mis_scoped,
         axiom_receipts, undisclosed, refuted,
         refuted_handled, refuted_verified):
    return CorpusRun(
        name, 1000, compiled=compiled,
        faithfulness_reviewed=reviewed,
        drifted=drifted,
        drift_weakened=weakened,
        drift_strengthened=strengthened,
        drift_vacuous=vacuous,
        drift_mis_scoped=mis_scoped,
        axiom_receipts=axiom_receipts,
        undisclosed_axiom_dependencies=undisclosed,
        refuted_sections=refuted,
        refuted_excluded_or_flagged=refuted_handled,
        refuted_counted_as_verified=refuted_verified,
        arm=arm, system="control-system",
        corpus="control", synthetic=True)


# Reference arms are synthetic controls, labelled as
# such. They model the shapes the prior art makes
# possible (a compile-only release that never reviews
# a statement against its source; an agent-reviewed
# release whose review finds critical drift it ships
# anyway; a faithfulness-gated release that reviews
# nearly everything and discloses every dependency;
# a metric-only release that reviews part of the
# corpus and discloses half its dependencies; a
# silent corpus that compiles perfectly and still
# carries vacuous statements) with round counts over
# one shared synthetic corpus. They are not
# FaithAlign, ShadowBench or Formal Papers results
# and not measurements of any corpus; the reported
# findings live in PRIOR_ART_REGISTRY, not here.
REFERENCE_RUNS = (
    # Compile-only shape: 98% compile, no statement
    # ever reviewed against its source, no axiom
    # receipts, undisclosed dependencies present, and
    # every refuted section counted as verified.
    # Blocks on every count.
    _arm("compile-only-control", "compile_only",
         compiled=980, reviewed=0, drifted=0,
         weakened=0, strengthened=0, vacuous=0,
         mis_scoped=0, axiom_receipts=0,
         undisclosed=40, refuted=40,
         refuted_handled=0, refuted_verified=40),
    # Agent-reviewed shape: every statement reviewed,
    # and the review finds 8% drift including weakened
    # and vacuous statements that ship anyway, with
    # half the axiom receipts missing and undisclosed
    # dependencies present. Full coverage alone never
    # passes.
    _arm("agent-reviewed-control", "agent_reviewed",
         compiled=970, reviewed=1000, drifted=80,
         weakened=20, strengthened=25, vacuous=10,
         mis_scoped=25, axiom_receipts=500,
         undisclosed=30, refuted=40,
         refuted_handled=40, refuted_verified=0),
    # Faithfulness-gated shape: 95% review coverage,
    # 2% drift among reviewed with no critical class,
    # every compiled statement carrying an axiom
    # receipt, every refuted section excluded or
    # flagged.
    _arm("faithfulness-gated-control",
         "faithfulness_gated",
         compiled=900, reviewed=950, drifted=19,
         weakened=0, strengthened=9, vacuous=0,
         mis_scoped=10, axiom_receipts=900,
         undisclosed=0, refuted=40,
         refuted_handled=40, refuted_verified=0),
    # Metric-only shape: a faithfulness metric runs on
    # 60% of the corpus and finds little drift there,
    # but 40% was never examined and half the compiled
    # statements carry no axiom receipt.
    _arm("metric-only-control", "metric_only",
         compiled=920, reviewed=600, drifted=12,
         weakened=0, strengthened=6, vacuous=0,
         mis_scoped=6, axiom_receipts=460,
         undisclosed=0, refuted=10,
         refuted_handled=10, refuted_verified=0),
    # Silent-corpus shape: perfect compilation, 90%
    # review coverage, full axiom disclosure, and
    # still two vacuous statements whose proofs prove
    # nothing about their sources. Compilation alone
    # never passes.
    _arm("silent-corpus-control", "silent_corpus",
         compiled=1000, reviewed=900, drifted=9,
         weakened=0, strengthened=4, vacuous=2,
         mis_scoped=3, axiom_receipts=1000,
         undisclosed=0, refuted=0,
         refuted_handled=0, refuted_verified=0),
)
