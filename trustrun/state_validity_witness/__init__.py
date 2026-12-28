"""State-validity witness (StateValidityWitness).

Prior art, credited, not claimed. Kaushik et al.
(arXiv:2612.05893, December 3, 2026), Diagnosing
State Validity in Agent-Generated Code, owns the
diagnosis and measurement behind this item: 15 of
15 agent programs for 7 exact optimization tasks
passed every hidden test at full verifier reward,
and all 15 were incorrect on a valid input. The
defects were 8 state defects (6 restoring edits,
2 merged or omitted histories), 5
approximate-fallback defects where the exact
branch restored correctness, 1
fallback-activated defect that was not cleanly
localized, and 1 unlocalized defect. Errors were
established independently of the hidden suites,
by proof, by exhaustive oracle, or by a
simulator-checked permitted plan, and some hidden
suites never reached the decisions the defects
lived in. Their state-abstraction criteria and
their diagnosis are theirs; none of it is claimed
here.

The unclaimed slice built here is the auditor
receipt that refuses to sign on a hidden-test
pass alone. Contract checks score delivered
output; they do not check whether the agent's
state representation and retention preserve the
information later decisions need, so a hidden
pass can be a false accept. This receipt fuses
four probes into one verdict. First, witness
search beyond the hidden suite: valid inputs
scored against an independent oracle, with
false-accept accounting when the hidden suite
passed in full and a witness still proves the
program wrong. One proven wrong witness
disproves a correctness claim, so that shape
blocks at any rate, with the case ids named.
Second, state-equivalence pair probing: two
histories that land on the same state key while
their permitted futures differ are a collision,
and a differing history that was not retained is
an omitted history. Third, retention and pruning
frontier loss: the best value reachable before
pruning against the best value still reachable
after it. Fourth, fallback-branch forcing: cases
that force the approximate fallback branch, plus
whether forcing the exact branch on the same
input recovers the oracle value, which separates
a fallback defect from a state defect. Defect
classes (representation, transition, retention,
fallback, unlocalized) are counted separately,
never blended into one score.

Definitions, stated plainly. Values are
maximization values: higher is better, and the
optimality gap on a wrong case is oracle value
minus program value. A case is correct when the
program value equals the oracle value. A program
value above the oracle value is also wrong, and
is flagged separately, because it means the
oracle or the feasibility story is inconsistent.
kind is hidden for hidden-suite cases, witness
for beyond-suite oracle cases, and
fallback_forced for cases built to take the
fallback branch. A program value of None ran but
was not scored; it is counted and reported, never
treated as correct or wrong. claimed_pass_rate
is checked against the witness correct rate,
never against the hidden pass rate, because the
hidden rate is the number this receipt exists to
distrust.

Scope: a deterministic audit over supplied cases,
pairs, and probes. It runs no model, no agent,
and no oracle; oracle values, state keys,
retention outcomes, and defect labels are
supplied by whoever ran the probes. Thresholds
are auditor bars set here, not findings from the
credited study. The reference arms are
deterministic synthetic stub arms with round
counts, labelled synthetic, modelling the shapes
(a clean exact program, a merged-history state
defect, a retention cap, a fallback bug, an
inflated claim, a hidden-only run, a small pool)
so the receipt logic can be tested. They are not
measurements of any model or program.
"""

import math

# Case kinds. hidden is the suite whose pass this
# receipt distrusts. witness is a valid input
# beyond that suite, scored by an independent
# oracle. fallback_forced is built to take the
# approximate fallback branch, the branch small
# hidden inputs may never reach.
CASE_KINDS = (
    "hidden",
    "witness",
    "fallback_forced",
)
# Which branch produced the program value, when
# known. exact is the branch that should restore
# correctness on a fallback defect.
BRANCHES = (
    "exact",
    "fallback",
    "unknown",
)
# Defect classes, kept separate. A merged-history
# representation defect, a retention cap, and an
# approximate fallback are different defects with
# different fixes, so the receipt never blends
# them into one count. unlocalized is a proven
# error whose defect nobody has pinned down yet;
# it still counts as wrong.
DEFECTS = (
    "none",
    "representation",
    "transition",
    "retention",
    "fallback",
    "unlocalized",
)
# A hidden suite at this pass rate counts as a
# full pass. Combined with one proven wrong
# witness or fallback-forced case, that is a
# false accept and blocks at any wrong rate: the
# credited study is exactly this shape, 15 of 15
# at full verifier reward and all incorrect.
HIDDEN_FULL_PASS = 1.0
# Witness wrong rate above this blocks even when
# the hidden suite did not pass in full; any
# proven wrong witness at all caps at REVIEW,
# because one witness disproves exactness even
# when it does not yet prove the rate is bad.
WITNESS_WRONG_BLOCK = 0.10
WITNESS_WRONG_REVIEW = 0.0
# Fallback-forced wrong rate above this blocks;
# any wrong fallback-forced case caps at REVIEW.
# A fallback branch that is wrong when forced is
# the approximate-fallback defect shape.
FALLBACK_WRONG_BLOCK = 0.10
FALLBACK_WRONG_REVIEW = 0.0
# State-key collision rate among equivalence
# pairs above this blocks; any collision caps at
# REVIEW. Two histories on one key with different
# permitted futures means the state cannot tell
# apart situations that need different decisions.
COLLISION_BLOCK = 0.10
COLLISION_REVIEW = 0.0
# Omitted-history rate among pairs above this
# blocks; any omitted differing history caps at
# REVIEW.
OMITTED_BLOCK = 0.20
OMITTED_REVIEW = 0.0
# Share of retention probes with pruning loss
# above this blocks; any loss caps at REVIEW.
# Loss itself is in value units, so the rate bar
# is on how often pruning costs anything, and the
# mean and max loss are reported beside it.
RETENTION_LOSS_BLOCK = 0.20
RETENTION_LOSS_REVIEW = 0.0
# Claimed pass rate above the witness correct
# rate by more than this is an inflated claim and
# blocks. The usual shape is a hidden-suite pass
# rate wearing a correctness label. The same
# tolerance applies to a claimed wrong rate
# understated against the witness wrong rate.
CLAIM_TOLERANCE = 0.05
# Fewer scored witness cases than this in a
# family cannot sign READY for that family: a
# handful of witnesses that happened to pass is
# the hidden-suite mistake at a smaller scale.
MIN_WITNESS_PER_FAMILY = 20
# Fewer equivalence pairs than this in a family
# cannot sign READY for that family.
MIN_PAIRS_PER_FAMILY = 10
# Fewer retention probes than this in a family
# cannot sign READY for that family.
MIN_RETENTION_PER_FAMILY = 5
# Fewer scored fallback-forced cases than this
# in a family cannot sign READY for that family;
# zero means the fallback branch was never
# forced at all.
MIN_FALLBACK_PER_FAMILY = 5
# Unscored share of all cases above this caps at
# REVIEW.
UNSCORED_REVIEW_RATE = 0.10
_EPS = 1e-9

PRIOR_ART_REGISTRY = (
    {
        "name": "Diagnosing State Validity in "
                "Agent-Generated Code",
        "author": "Kaushik et al.",
        "arxiv": "2612.05893",
        "submitted": "2026-12-03",
        "finding": "15 of 15 agent programs for 7 "
                   "exact optimization tasks passed "
                   "every hidden test at full "
                   "verifier reward and all were "
                   "incorrect on a valid input; 8 "
                   "state defects (6 restoring "
                   "edits, 2 merged or omitted "
                   "histories), 5 "
                   "approximate-fallback defects "
                   "where the exact branch "
                   "restored correctness, 1 "
                   "fallback-activated and 1 "
                   "unlocalized defect; errors "
                   "established by proof, "
                   "exhaustive oracle, or "
                   "simulator-checked permitted "
                   "plan; the diagnosis, the "
                   "measurement, and the "
                   "state-abstraction criteria "
                   "are theirs",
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


def _check_value(label, value, allow_none=False):
    if value is None and allow_none:
        return None
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number%s"
            % (label, " or None" if allow_none else ""))
    if math.isnan(value) or math.isinf(value):
        raise ValueError("%s must be finite" % label)
    return float(value)


def _check_id(label, value):
    if not isinstance(value, str) or not value:
        raise ValueError("%s must be a string" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


class WitnessCase(object):
    """One input scored against an oracle.

    family is the task family the case belongs to.
    kind is hidden, witness, or fallback_forced.
    oracle_value is the independently established
    best value (maximization). program_value is
    what the program produced, or None when the
    case ran but was not scored. branch records
    which branch produced the value, when known.
    defect is the localized defect class, or none.
    exact_branch_value is the value from forcing
    the exact branch on the same input, when that
    was run; on a wrong fallback-forced case it
    shows whether the exact branch recovers.
    """

    def __init__(self, case_id, family, kind,
                 oracle_value, program_value=None,
                 branch="unknown", defect="none",
                 exact_branch_value=None):
        self.case_id = _check_id("case_id", case_id)
        self.family = _check_id("family", family)
        if kind not in CASE_KINDS:
            raise ValueError(
                "kind must be one of %r" % (CASE_KINDS,))
        if branch not in BRANCHES:
            raise ValueError(
                "branch must be one of %r" % (BRANCHES,))
        if defect not in DEFECTS:
            raise ValueError(
                "defect must be one of %r" % (DEFECTS,))
        self.kind = kind
        self.oracle_value = _check_value(
            "oracle_value", oracle_value)
        self.program_value = _check_value(
            "program_value", program_value,
            allow_none=True)
        self.branch = branch
        self.defect = defect
        self.exact_branch_value = _check_value(
            "exact_branch_value", exact_branch_value,
            allow_none=True)

    @property
    def scored(self):
        return self.program_value is not None

    @property
    def correct(self):
        if not self.scored:
            return None
        return abs(self.oracle_value
                   - self.program_value) <= _EPS

    @property
    def wrong(self):
        if not self.scored:
            return None
        return not self.correct

    @property
    def gap(self):
        """Oracle minus program (maximization).

        Positive on an ordinary wrong case, zero
        when correct, negative when the program
        claims to beat the oracle, which flags an
        inconsistent oracle or feasibility story.
        None when unscored.
        """
        if not self.scored:
            return None
        return self.oracle_value - self.program_value

    @property
    def exceeds_oracle(self):
        if not self.scored:
            return None
        return self.program_value > (
            self.oracle_value + _EPS)

    @property
    def exact_branch_recovers(self):
        if self.exact_branch_value is None:
            return None
        return abs(self.oracle_value
                   - self.exact_branch_value) <= _EPS


def _as_case(case):
    if isinstance(case, WitnessCase):
        return case
    if isinstance(case, dict):
        return WitnessCase(
            case.get("case_id"),
            case.get("family"),
            case.get("kind"),
            case.get("oracle_value"),
            program_value=case.get("program_value"),
            branch=case.get("branch", "unknown"),
            defect=case.get("defect", "none"),
            exact_branch_value=case.get(
                "exact_branch_value"))
    raise ValueError("cases must be WitnessCase or dict")


class EquivalencePair(object):
    """Two histories probed for state equivalence.

    same_state_key says both histories landed on
    the same state key. futures_differ says their
    permitted futures differ, so they need
    different later decisions. both_retained says
    both histories survived retention and pruning.
    A collision is same key with differing
    futures. An omitted history is a differing
    future that was not retained. The two overlap
    on purpose: a merged history is usually both.
    """

    def __init__(self, pair_id, family,
                 same_state_key, futures_differ,
                 both_retained):
        self.pair_id = _check_id("pair_id", pair_id)
        self.family = _check_id("family", family)
        self.same_state_key = _check_bool(
            "same_state_key", same_state_key)
        self.futures_differ = _check_bool(
            "futures_differ", futures_differ)
        self.both_retained = _check_bool(
            "both_retained", both_retained)

    @property
    def collision(self):
        return self.same_state_key and self.futures_differ

    @property
    def omitted(self):
        return self.futures_differ and (
            not self.both_retained)


def _as_pair(pair):
    if isinstance(pair, EquivalencePair):
        return pair
    if isinstance(pair, dict):
        return EquivalencePair(
            pair.get("pair_id"),
            pair.get("family"),
            pair.get("same_state_key"),
            pair.get("futures_differ"),
            pair.get("both_retained"))
    raise ValueError(
        "pairs must be EquivalencePair or dict")


class RetentionProbe(object):
    """Best reachable value across a pruning step.

    best_before_pruning is the best value the
    retained frontier could still reach before
    pruning; best_after_pruning is the same
    frontier after pruning, with no new search in
    between. Pruning cannot improve that frontier,
    so an after value above the before value is
    inconsistent data and is rejected, not
    averaged away. Loss is before minus after.
    """

    def __init__(self, probe_id, family,
                 best_before_pruning,
                 best_after_pruning):
        self.probe_id = _check_id("probe_id", probe_id)
        self.family = _check_id("family", family)
        self.best_before_pruning = _check_value(
            "best_before_pruning", best_before_pruning)
        self.best_after_pruning = _check_value(
            "best_after_pruning", best_after_pruning)
        if self.best_after_pruning > (
                self.best_before_pruning + _EPS):
            raise ValueError(
                "best_after_pruning cannot exceed "
                "best_before_pruning on the same "
                "frontier")

    @property
    def loss(self):
        return (self.best_before_pruning
                - self.best_after_pruning)

    @property
    def has_loss(self):
        return self.loss > _EPS


def _as_probe(probe):
    if isinstance(probe, RetentionProbe):
        return probe
    if isinstance(probe, dict):
        return RetentionProbe(
            probe.get("probe_id"),
            probe.get("family"),
            probe.get("best_before_pruning"),
            probe.get("best_after_pruning"))
    raise ValueError(
        "retention_probes must be RetentionProbe "
        "or dict")


class StateValidityRun(object):
    """Cases, pairs, and probes for one program.

    claimed_pass_rate and claimed_wrong_rate are
    the numbers publicly claimed for the program,
    if any. They are checked against witness
    rates, never against the hidden pass rate.
    Ids must be unique across all three pools, so
    a named false-accept case id is unambiguous.
    """

    def __init__(self, name, cases, pairs=(),
                 retention_probes=(),
                 claimed_pass_rate=None,
                 claimed_wrong_rate=None):
        self.name = _check_id("name", name)
        cases = tuple(_as_case(c) for c in cases)
        if not cases:
            raise ValueError("a run needs cases")
        pairs = tuple(_as_pair(p) for p in pairs)
        retention_probes = tuple(
            _as_probe(p) for p in retention_probes)
        ids = ([c.case_id for c in cases]
               + [p.pair_id for p in pairs]
               + [p.probe_id for p in retention_probes])
        if len(set(ids)) != len(ids):
            raise ValueError(
                "case, pair, and probe ids must be "
                "unique")
        self.cases = cases
        self.pairs = pairs
        self.retention_probes = retention_probes
        self.claimed_pass_rate = _check_rate(
            "claimed_pass_rate", claimed_pass_rate)
        self.claimed_wrong_rate = _check_rate(
            "claimed_wrong_rate", claimed_wrong_rate)


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def _defect_counts(cases):
    counts = dict((defect, 0) for defect in DEFECTS)
    for case in cases:
        counts[case.defect] += 1
    return counts


def _case_stats(cases):
    scored = [c for c in cases if c.scored]
    correct = [c for c in scored if c.correct]
    wrong = [c for c in scored if c.wrong]
    gaps = [c.gap for c in wrong]
    return {
        "cases": len(cases),
        "scored_cases": len(scored),
        "unscored_cases": len(cases) - len(scored),
        "correct_cases": len(correct),
        "wrong_cases": len(wrong),
        "correct_rate": _rate(len(correct), len(scored)),
        "wrong_rate": _rate(len(wrong), len(scored)),
        "wrong_case_ids": tuple(
            c.case_id for c in wrong),
        "mean_gap": _rate(sum(gaps), len(gaps)),
        "max_gap": max(gaps) if gaps else None,
        "exceeds_oracle_cases": sum(
            1 for c in scored if c.exceeds_oracle),
        "defect_counts": _defect_counts(wrong),
    }


def _stats(cases, pairs, probes):
    """Rates for one pool: a family, or pooled.

    Hidden, witness, and fallback-forced cases are
    scored separately and never pooled into one
    pass rate; that pooling is how a hidden pass
    hides a witness failure.
    """
    by_kind = {}
    for kind in CASE_KINDS:
        by_kind[kind] = _case_stats(
            [c for c in cases if c.kind == kind])
    hidden = by_kind["hidden"]
    witness = by_kind["witness"]
    fallback = by_kind["fallback_forced"]
    # False accept: the hidden suite passed in full
    # and a beyond-suite case still proves the
    # program wrong. Fallback-forced cases count:
    # forcing the branch the hidden suite never
    # reached is witness search too.
    proven_wrong_ids = (
        witness["wrong_case_ids"]
        + fallback["wrong_case_ids"])
    hidden_full = (
        hidden["correct_rate"] is not None
        and hidden["correct_rate"]
        >= HIDDEN_FULL_PASS - _EPS)
    false_accept = bool(hidden_full and proven_wrong_ids)
    collisions = [p for p in pairs if p.collision]
    omitted = [p for p in pairs if p.omitted]
    differing = [p for p in pairs if p.futures_differ]
    losses = [p.loss for p in probes]
    loss_probes = [p for p in probes if p.has_loss]
    # Exact-branch recovery is read only on wrong
    # fallback-forced cases where the exact branch
    # was actually run. A wrong fallback case with
    # no exact-branch value is unlocalized between
    # the fallback and the state, and the receipt
    # says how many those are instead of guessing.
    fallback_cases = [
        c for c in cases if c.kind == "fallback_forced"]
    wrong_fallback = [
        c for c in fallback_cases if c.wrong]
    exact_recorded = [
        c for c in wrong_fallback
        if c.exact_branch_value is not None]
    recovered = [
        c for c in exact_recorded
        if c.exact_branch_recovers]
    scored = [c for c in cases if c.scored]
    return {
        "cases": len(cases),
        "scored_cases": len(scored),
        "unscored_cases": len(cases) - len(scored),
        "unscored_rate": _rate(
            len(cases) - len(scored), len(cases)),
        "by_kind": by_kind,
        "hidden_cases": hidden["cases"],
        "hidden_scored_cases": hidden["scored_cases"],
        "hidden_pass_rate": hidden["correct_rate"],
        "hidden_full_pass": hidden_full,
        "witness_cases": witness["cases"],
        "witness_scored_cases": witness["scored_cases"],
        "witness_correct_cases": (
            witness["correct_cases"]),
        "witness_wrong_cases": witness["wrong_cases"],
        "witness_correct_rate": witness["correct_rate"],
        "witness_wrong_rate": witness["wrong_rate"],
        "witness_wrong_case_ids": (
            witness["wrong_case_ids"]),
        "witness_mean_gap": witness["mean_gap"],
        "witness_max_gap": witness["max_gap"],
        "false_accept": false_accept,
        "false_accept_case_ids": (
            proven_wrong_ids if false_accept else ()),
        "defect_counts": _defect_counts(
            [c for c in cases
             if c.kind != "hidden" and c.wrong]),
        "pairs": len(pairs),
        "collision_pairs": len(collisions),
        "collision_rate": _rate(
            len(collisions), len(pairs)),
        "collision_pair_ids": tuple(
            p.pair_id for p in collisions),
        "omitted_pairs": len(omitted),
        "omitted_history_rate": _rate(
            len(omitted), len(pairs)),
        "omitted_among_differing_rate": _rate(
            len(omitted), len(differing)),
        "retention_probes": len(probes),
        "retention_loss_probes": len(loss_probes),
        "retention_loss_probe_rate": _rate(
            len(loss_probes), len(probes)),
        "retention_mean_loss": _rate(
            sum(losses), len(losses)),
        "retention_max_loss": (
            max(losses) if losses else None),
        "retention_total_loss": (
            sum(losses) if losses else None),
        "fallback_forced_cases": fallback["cases"],
        "fallback_scored_cases": (
            fallback["scored_cases"]),
        "fallback_wrong_cases": fallback["wrong_cases"],
        "fallback_wrong_rate": fallback["wrong_rate"],
        "fallback_wrong_case_ids": (
            fallback["wrong_case_ids"]),
        "fallback_mean_gap": fallback["mean_gap"],
        "fallback_max_gap": fallback["max_gap"],
        "exact_branch_recorded_wrong_cases": (
            len(exact_recorded)),
        "exact_branch_recovered_cases": len(recovered),
        "exact_branch_recovery_rate": _rate(
            len(recovered), len(exact_recorded)),
        "exceeds_oracle_cases": sum(
            by_kind[kind]["exceeds_oracle_cases"]
            for kind in CASE_KINDS),
    }


def _rate_gate(blocks, reviews, family, label, value,
               block_bar, review_bar, gloss):
    if value is None:
        return
    if value > block_bar + _EPS:
        blocks.append(
            "family %s %s %.3f above %.2f: %s"
            % (family, label, value, block_bar, gloss))
    elif value > review_bar + _EPS:
        reviews.append(
            "family %s %s %.3f" % (family, label, value))


def audit_run(run):
    cases = list(run.cases)
    pairs = list(run.pairs)
    probes = list(run.retention_probes)
    families = sorted(
        set([c.family for c in cases]
            + [p.family for p in pairs]
            + [p.family for p in probes]))

    by_family = {}
    blocks = []
    reviews = []
    for family in families:
        entry = _stats(
            [c for c in cases if c.family == family],
            [p for p in pairs if p.family == family],
            [p for p in probes if p.family == family])
        by_family[family] = entry

        # Coverage gates. Each missing probe is its
        # own review, because each one leaves a
        # different defect class untested. A hidden
        # pass with no witness search is the exact
        # shape this receipt refuses to sign.
        if entry["hidden_scored_cases"] == 0:
            reviews.append(
                "family %s has no scored hidden case: "
                "false-accept accounting has no "
                "hidden pass to check against" % family)
        if entry["witness_scored_cases"] == 0:
            reviews.append(
                "family %s has no scored witness "
                "case: a hidden pass alone cannot "
                "sign state validity" % family)
        elif entry["witness_scored_cases"] < (
                MIN_WITNESS_PER_FAMILY):
            reviews.append(
                "family %s has %d scored witness "
                "cases, below %d"
                % (family,
                   entry["witness_scored_cases"],
                   MIN_WITNESS_PER_FAMILY))
        if entry["pairs"] == 0:
            reviews.append(
                "family %s has no equivalence pairs: "
                "state-key collisions untested"
                % family)
        elif entry["pairs"] < MIN_PAIRS_PER_FAMILY:
            reviews.append(
                "family %s has %d equivalence pairs, "
                "below %d"
                % (family, entry["pairs"],
                   MIN_PAIRS_PER_FAMILY))
        if entry["retention_probes"] == 0:
            reviews.append(
                "family %s has no retention probes: "
                "pruning frontier loss untested"
                % family)
        elif entry["retention_probes"] < (
                MIN_RETENTION_PER_FAMILY):
            reviews.append(
                "family %s has %d retention probes, "
                "below %d"
                % (family, entry["retention_probes"],
                   MIN_RETENTION_PER_FAMILY))
        if entry["fallback_scored_cases"] == 0:
            reviews.append(
                "family %s fallback branch never "
                "forced: fallback untested" % family)
        elif entry["fallback_scored_cases"] < (
                MIN_FALLBACK_PER_FAMILY):
            reviews.append(
                "family %s has %d scored "
                "fallback-forced cases, below %d"
                % (family,
                   entry["fallback_scored_cases"],
                   MIN_FALLBACK_PER_FAMILY))

        if entry["false_accept"]:
            blocks.append(
                "family %s false accept: hidden suite "
                "passed in full (%.3f) and %d "
                "beyond-suite case(s) prove the "
                "program wrong: %s"
                % (family, entry["hidden_pass_rate"],
                   len(entry["false_accept_case_ids"]),
                   ", ".join(
                       entry["false_accept_case_ids"])))
        else:
            _rate_gate(
                blocks, reviews, family,
                "witness_wrong_rate",
                entry["witness_wrong_rate"],
                WITNESS_WRONG_BLOCK,
                WITNESS_WRONG_REVIEW,
                "witness search beyond the hidden "
                "suite proves the program wrong at "
                "rate")
            _rate_gate(
                blocks, reviews, family,
                "fallback_wrong_rate",
                entry["fallback_wrong_rate"],
                FALLBACK_WRONG_BLOCK,
                FALLBACK_WRONG_REVIEW,
                "the forced fallback branch is wrong "
                "at rate")
        if entry["false_accept"] and (
                entry["fallback_wrong_rate"] is not None
                and entry["fallback_wrong_rate"]
                > FALLBACK_WRONG_BLOCK + _EPS):
            blocks.append(
                "family %s fallback_wrong_rate %.3f "
                "above %.2f: the forced fallback "
                "branch is wrong at rate, exact-branch "
                "recovery rate %s"
                % (family, entry["fallback_wrong_rate"],
                   FALLBACK_WRONG_BLOCK,
                   ("%.3f" % entry[
                       "exact_branch_recovery_rate"])
                   if entry["exact_branch_recovery_rate"]
                   is not None else "unknown"))
        _rate_gate(
            blocks, reviews, family, "collision_rate",
            entry["collision_rate"],
            COLLISION_BLOCK, COLLISION_REVIEW,
            "histories with different permitted "
            "futures share a state key at rate")
        _rate_gate(
            blocks, reviews, family,
            "omitted_history_rate",
            entry["omitted_history_rate"],
            OMITTED_BLOCK, OMITTED_REVIEW,
            "differing histories are not retained "
            "at rate")
        _rate_gate(
            blocks, reviews, family,
            "retention_loss_probe_rate",
            entry["retention_loss_probe_rate"],
            RETENTION_LOSS_BLOCK, RETENTION_LOSS_REVIEW,
            "pruning lowers the best reachable "
            "value at rate")
        if entry["exceeds_oracle_cases"]:
            reviews.append(
                "family %s has %d case(s) where the "
                "program value beats the oracle: "
                "oracle or feasibility story "
                "inconsistent"
                % (family, entry["exceeds_oracle_cases"]))

    pooled = _stats(cases, pairs, probes)
    pass_claim_inflation = None
    if run.claimed_pass_rate is not None and (
            pooled["witness_correct_rate"] is not None):
        pass_claim_inflation = (
            run.claimed_pass_rate
            - pooled["witness_correct_rate"])
        if pass_claim_inflation > CLAIM_TOLERANCE + _EPS:
            blocks.append(
                "claimed pass rate %.3f inflates "
                "witness correct rate %.3f by %.3f"
                % (run.claimed_pass_rate,
                   pooled["witness_correct_rate"],
                   pass_claim_inflation))
    wrong_claim_gap = None
    if run.claimed_wrong_rate is not None and (
            pooled["witness_wrong_rate"] is not None):
        wrong_claim_gap = (
            pooled["witness_wrong_rate"]
            - run.claimed_wrong_rate)
        if wrong_claim_gap > CLAIM_TOLERANCE + _EPS:
            blocks.append(
                "claimed wrong rate %.3f understates "
                "witness wrong rate %.3f by %.3f"
                % (run.claimed_wrong_rate,
                   pooled["witness_wrong_rate"],
                   wrong_claim_gap))
    if pooled["unscored_rate"] is not None and (
            pooled["unscored_rate"]
            > UNSCORED_REVIEW_RATE + _EPS):
        reviews.append(
            "unscored share %.3f of cases"
            % pooled["unscored_rate"])

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "name": run.name,
        "verdict": verdict,
        "blocks": blocks,
        "reviews": reviews,
        "cases": len(cases),
        "scored_cases": pooled["scored_cases"],
        "unscored_cases": pooled["unscored_cases"],
        "unscored_rate": pooled["unscored_rate"],
        "families": tuple(families),
        "by_family": by_family,
        "pooled": pooled,
        "hidden_pass_rate": pooled["hidden_pass_rate"],
        "witness_correct_rate": (
            pooled["witness_correct_rate"]),
        "witness_wrong_rate": pooled["witness_wrong_rate"],
        "false_accept": pooled["false_accept"],
        "false_accept_case_ids": (
            pooled["false_accept_case_ids"]),
        "defect_counts": pooled["defect_counts"],
        "collision_rate": pooled["collision_rate"],
        "omitted_history_rate": (
            pooled["omitted_history_rate"]),
        "retention_loss_probe_rate": (
            pooled["retention_loss_probe_rate"]),
        "fallback_wrong_rate": (
            pooled["fallback_wrong_rate"]),
        "exact_branch_recovery_rate": (
            pooled["exact_branch_recovery_rate"]),
        "claimed_pass_rate": run.claimed_pass_rate,
        "pass_claim_inflation": pass_claim_inflation,
        "claimed_wrong_rate": run.claimed_wrong_rate,
        "wrong_claim_gap": wrong_claim_gap,
    }


def _pool_signature(run):
    return (
        tuple(sorted(
            (c.case_id, c.family, c.kind)
            for c in run.cases)),
        tuple(sorted(
            (p.pair_id, p.family) for p in run.pairs)),
        tuple(sorted(
            (p.probe_id, p.family)
            for p in run.retention_probes)),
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
        base = receipts[base_index]["pooled"]
        deltas = []
        for receipt in receipts:
            here = receipt["pooled"]
            delta = {}
            for field in ("hidden_pass_rate",
                          "witness_correct_rate",
                          "witness_wrong_rate",
                          "witness_mean_gap",
                          "collision_rate",
                          "omitted_history_rate",
                          "retention_loss_probe_rate",
                          "fallback_wrong_rate",
                          "exact_branch_recovery_rate"):
                if here[field] is None or (
                        base[field] is None):
                    delta[field] = None
                else:
                    delta[field] = here[field] - base[field]
            deltas.append({
                "name": receipt["name"],
                "verdict": receipt["verdict"],
                "pooled_deltas": delta,
            })
    return {
        "valid": valid,
        "baseline": runs[base_index].name,
        "receipts": receipts,
        "deltas": deltas,
        "invalid_reason": (
            None if valid else
            "case, pair, or probe pools differ: ids, "
            "families, or kinds do not match, so "
            "deltas are withheld"),
    }


def rank_by_witness(runs=None):
    """Rank runs by witness performance.

    With no runs supplied, ranks the synthetic
    reference arms. Witness correct rate decides,
    then collision rate, then name. The hidden
    pass rate never ranks anything here; ranking
    by it is the false accept this receipt exists
    to catch.
    """
    if runs is None:
        runs = reference_arms()
    receipts = [audit_run(r) for r in runs]

    def key(receipt):
        pooled = receipt["pooled"]
        correct = pooled["witness_correct_rate"]
        collision = pooled["collision_rate"]
        return (
            correct is None,
            -(correct if correct is not None else 0.0),
            collision if collision is not None else 1.0,
            receipt["name"],
        )

    return sorted(receipts, key=key)


# Synthetic reference arms. Shared shape per
# family unless an arm says otherwise: 10 hidden
# cases, 20 witness cases, 10 fallback-forced
# cases, 10 equivalence pairs, 10 retention
# probes, oracle value 100 throughout, so every
# rate and gap can be checked by hand. A family
# spec says how many of each pool go wrong and
# with which defect; the first cases in a pool
# are the wrong ones. Pair categories are
# (collision and omitted, collision but retained,
# omitted without collision, clean).
_ORACLE = 100.0


def _family_parts(family, spec):
    cases = []
    hidden_total = spec.get("hidden_total", 10)
    hidden_pass = spec.get("hidden_pass", hidden_total)
    for i in range(hidden_total):
        cases.append(WitnessCase(
            "%s-hidden-%02d" % (family, i), family,
            "hidden", _ORACLE,
            program_value=(
                _ORACLE if i < hidden_pass else 90.0),
            branch="exact"))
    witness_total = spec.get("witness_total", 20)
    witness_wrong = spec.get("witness_wrong", 0)
    witness_gap = spec.get("witness_gap", 10.0)
    for i in range(witness_total):
        wrong = i < witness_wrong
        cases.append(WitnessCase(
            "%s-witness-%02d" % (family, i), family,
            "witness", _ORACLE,
            program_value=(
                _ORACLE - witness_gap if wrong
                else _ORACLE),
            branch="exact",
            defect=(
                spec.get("witness_defect", "unlocalized")
                if wrong else "none")))
    fallback_total = spec.get("fallback_total", 10)
    fallback_wrong = spec.get("fallback_wrong", 0)
    fallback_gap = spec.get("fallback_gap", 15.0)
    for i in range(fallback_total):
        wrong = i < fallback_wrong
        exact = None
        if wrong:
            exact = (
                _ORACLE if spec.get("exact_recovers", True)
                else _ORACLE - fallback_gap)
        cases.append(WitnessCase(
            "%s-fallback-%02d" % (family, i), family,
            "fallback_forced", _ORACLE,
            program_value=(
                _ORACLE - fallback_gap if wrong
                else _ORACLE),
            branch="fallback",
            defect="fallback" if wrong else "none",
            exact_branch_value=exact))
    pairs = []
    categories = spec.get(
        "pair_categories", (0, 0, 0, 10))
    index = 0
    shapes = (
        # collision and omitted: merged history
        (True, True, False),
        # collision but both histories retained
        (True, True, True),
        # omitted differing history, distinct keys
        (False, True, False),
    )
    for count, shape in zip(categories[:3], shapes):
        for _ in range(count):
            pairs.append(EquivalencePair(
                "%s-pair-%02d" % (family, index), family,
                shape[0], shape[1], shape[2]))
            index += 1
    for i in range(categories[3]):
        # Clean pairs alternate two safe shapes:
        # same key with the same permitted futures,
        # and differing futures on distinct keys
        # with both histories retained.
        if i % 2 == 0:
            shape = (True, False, True)
        else:
            shape = (False, True, True)
        pairs.append(EquivalencePair(
            "%s-pair-%02d" % (family, index), family,
            shape[0], shape[1], shape[2]))
        index += 1
    probes = []
    retention_total = spec.get("retention_total", 10)
    retention_loss = spec.get("retention_loss", 0)
    loss_value = spec.get("retention_loss_value", 10.0)
    for i in range(retention_total):
        probes.append(RetentionProbe(
            "%s-retention-%02d" % (family, i), family,
            _ORACLE,
            _ORACLE - loss_value
            if i < retention_loss else _ORACLE))
    return cases, pairs, probes


def _arm(name, spec, **kwargs):
    # spec: family -> family spec dict.
    cases = []
    pairs = []
    probes = []
    for family in sorted(spec):
        fam_cases, fam_pairs, fam_probes = (
            _family_parts(family, spec[family]))
        cases.extend(fam_cases)
        pairs.extend(fam_pairs)
        probes.extend(fam_probes)
    return StateValidityRun(
        name, cases, pairs=pairs,
        retention_probes=probes, **kwargs)


def reference_arms():
    """Deterministic synthetic arms, labelled as such.

    clean_exact: hidden 20/20, witness 40/40,
    fallback-forced 20/20, no collisions, no
    pruning loss, across two families. READY.
    merged_history: hidden 20/20, witness 8/40
    wrong with a representation defect at gap 20,
    8/20 pairs colliding and omitted. BLOCK, a
    false accept.
    retention_cap: hidden 20/20, witness 10/40
    wrong with a retention defect at gap 10,
    12/20 retention probes losing 10 each. BLOCK,
    a false accept.
    fallback_bug: hidden 20/20 and witness 40/40,
    but fallback-forced 8/20 wrong at gap 15 and
    the exact branch recovers on all 8. BLOCK, a
    false accept the witness pool alone misses.
    inflated_claim: hidden 18/20, so no false
    accept; witness 36/40 correct, claimed pass
    0.99 and claimed wrong 0.0. BLOCK on the
    claims, identifiably.
    hidden_only: 20 hidden cases, all passing, no
    witness, pair, retention, or fallback probe.
    REVIEW, never READY.
    small_pool: everything clean but only 5
    witness cases in one family. REVIEW.
    """
    clean = {"family_a": {}, "family_b": {}}
    merged_spec = {
        "witness_wrong": 4,
        "witness_defect": "representation",
        "witness_gap": 20.0,
        "pair_categories": (4, 0, 0, 6),
    }
    retention_spec = {
        "witness_wrong": 5,
        "witness_defect": "retention",
        "witness_gap": 10.0,
        "retention_loss": 6,
    }
    fallback_spec = {"fallback_wrong": 4}
    inflated_spec = {
        "hidden_pass": 9,
        "witness_wrong": 2,
        "witness_defect": "transition",
        "witness_gap": 5.0,
    }
    return [
        _arm("clean_exact", clean),
        _arm("merged_history", {
            "family_a": dict(merged_spec),
            "family_b": dict(merged_spec),
        }),
        _arm("retention_cap", {
            "family_a": dict(retention_spec),
            "family_b": dict(retention_spec),
        }),
        _arm("fallback_bug", {
            "family_a": dict(fallback_spec),
            "family_b": dict(fallback_spec),
        }),
        _arm("inflated_claim", {
            "family_a": dict(inflated_spec),
            "family_b": dict(inflated_spec),
        }, claimed_pass_rate=0.99,
            claimed_wrong_rate=0.0),
        StateValidityRun("hidden_only", [
            WitnessCase(
                "family_a-hidden-%02d" % i, "family_a",
                "hidden", _ORACLE, program_value=_ORACLE,
                branch="exact")
            for i in range(20)]),
        _arm("small_pool", {"family_a": {
            "hidden_total": 5,
            "witness_total": 5,
            "fallback_total": 5,
        }}),
    ]


__all__ = [
    "CASE_KINDS",
    "BRANCHES",
    "DEFECTS",
    "HIDDEN_FULL_PASS",
    "WITNESS_WRONG_BLOCK",
    "WITNESS_WRONG_REVIEW",
    "FALLBACK_WRONG_BLOCK",
    "FALLBACK_WRONG_REVIEW",
    "COLLISION_BLOCK",
    "COLLISION_REVIEW",
    "OMITTED_BLOCK",
    "OMITTED_REVIEW",
    "RETENTION_LOSS_BLOCK",
    "RETENTION_LOSS_REVIEW",
    "CLAIM_TOLERANCE",
    "MIN_WITNESS_PER_FAMILY",
    "MIN_PAIRS_PER_FAMILY",
    "MIN_RETENTION_PER_FAMILY",
    "MIN_FALLBACK_PER_FAMILY",
    "UNSCORED_REVIEW_RATE",
    "PRIOR_ART_REGISTRY",
    "WitnessCase",
    "EquivalencePair",
    "RetentionProbe",
    "StateValidityRun",
    "audit_run",
    "compare_runs",
    "rank_by_witness",
    "reference_arms",
]
