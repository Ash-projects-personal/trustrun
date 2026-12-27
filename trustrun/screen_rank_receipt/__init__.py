"""Screening decision receipt (ScreenRankReceipt).

Prior art, credited, not claimed. Chen, Li, Huang,
Yin, Shang and Qin, "CATS: Evaluating Agentic LLMs
Without Rollouts via Capability-Aware Trajectory
Scoring" (arXiv:2612.11019, submitted 2026-12-07)
owns zero-rollout scoring: capability spans in
verified teacher trajectories, next-token rank
signals, First-k sparse turn selection. On seven
cross-family instruction-tuned models it recovers
the exact rollout ranking, macro Spearman 0.975
across ten capabilities, at over 30x less compute,
and it frames itself as a screening stage that
complements targeted live rollouts rather than
replacing them. Static trajectory scoring by
next-token prediction (Yu et al., 2026, as cited by
CATS) and offline preference evaluation of paired
comparisons are also prior art.

The unclaimed slice built here is the decision
receipt for acting on a screen. A rank correlation
does not say whether the candidates a screen
rejected were safe to reject. This receipt audits
the decision itself: which candidates advanced,
were held, or were rejected on screen scores alone;
whether any rejected candidate's rollout score, when
one exists, would have passed (a false reject, the
error a screen exists to avoid and the one its
headline correlation can hide); whether advanced
candidates failed rollout (false advances); whether
the cutoff sat inside a near tie, where screen noise
rather than capability decided; which required
capabilities the screen never evidenced, so no
rejection can rest on them (the blind-spot
declaration); whether rejects were ever validated
by rollout at all, or the screen's rejects are
simply unmeasured; and whether the claimed compute
saving matches the costs supplied. Spearman and
Kendall agreement between screen and rollout ranks
are reported, but they gate alongside the decision
errors, never instead of them: a screen can rank
seven models at 0.975 and still reject the one
candidate that would have passed.

Scope, stated plainly: a deterministic audit over a
supplied candidate ledger. It runs no model, no
screen, and no rollout; screen and rollout scores
are supplied by whoever ran them. Thresholds are
auditor bars set here, not findings from any paper.
The reference arms are deterministic synthetic stub
arms with round scores, labelled synthetic,
modelling the shapes (an exact-rank screen, a
blind-spot rejection, a near-tie false reject, an
inflated compute claim, unvalidated rejects, a
scrambled ranking) so the receipt logic can be
tested. They are not paper results and not
measurements of any system.
"""

import math

DECISIONS = ("advance", "hold", "reject")
# Fewer candidates than this cannot sign READY. The
# CATS cohort itself is seven models; below that a
# perfect rank correlation is weak evidence.
MIN_CANDIDATES = 7
# Screen/rollout Spearman below this blocks trusting
# the screen to reject anyone. Auditor bar set here.
SPEARMAN_BLOCK_FLOOR = 0.80
# Spearman below this caps at REVIEW.
SPEARMAN_REVIEW_FLOOR = 0.95
# Cutoff margin at or below this, in screen-score
# units, is a near tie: the last advance and first
# reject are inside plausible screen noise.
NEAR_TIE_MARGIN = 0.02
# Claimed compute saving above this multiple of the
# measured saving is an inflated claim.
COMPUTE_CLAIM_TOLERANCE = 1.10
# Reject-validation coverage below this caps at
# REVIEW: most rejects were never checked.
MIN_REJECT_VALIDATION = 0.50

PRIOR_ART_REGISTRY = (
    {
        "name": "CATS: Evaluating Agentic LLMs "
                "Without Rollouts via "
                "Capability-Aware Trajectory "
                "Scoring",
        "author": "Chen, Li, Huang, Yin, Shang "
                  "and Qin",
        "arxiv": "2612.11019",
        "submitted": "2026-12-07",
        "finding": "zero-rollout capability-aware "
                   "trajectory scoring recovers the "
                   "exact rollout ranking of seven "
                   "cross-family models, macro "
                   "Spearman 0.975 across ten "
                   "capabilities, over 30x less "
                   "compute; the scoring method and "
                   "the screening framing are "
                   "theirs, not claimed here",
    },
    {
        "name": "Static trajectory scoring",
        "author": "Yu et al., as cited by CATS",
        "arxiv": None,
        "submitted": None,
        "finding": "next-token prediction over "
                   "fixed verified teacher "
                   "trajectories as a zero-rollout "
                   "alternative; prior art credited "
                   "through the CATS citation",
    },
    {
        "name": "Offline preference evaluation",
        "author": "prior art, general",
        "arxiv": None,
        "submitted": None,
        "finding": "paired-comparison offline "
                   "evaluation owns comparing two "
                   "candidates without rollouts; it "
                   "does not issue a reject decision "
                   "or declare capability blind "
                   "spots, which is the slice scored "
                   "here",
    },
)


def _check_score(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number or None" % label)
    if math.isnan(value) or math.isinf(value):
        raise ValueError(
            "%s must be finite" % label)
    return float(value)


class CandidateRecord(object):
    """One candidate in a screening decision.

    screen_score is the zero-rollout score the
    decision rested on; None means the candidate was
    decided without one, which is flagged, never
    treated as zero. rollout_score is the live
    rollout result when one was run, None when the
    candidate was never rolled out; a rejected
    candidate with no rollout score is an unvalidated
    reject, distinct from a validated one.
    decision is advance, hold, or reject.
    capability_scores maps capability name to screen
    score for capabilities the screen evidenced for
    this candidate. override_reason documents a
    decision that contradicts screen rank; without
    one, a rank inversion is flagged.
    """

    def __init__(self, candidate_id, screen_score=None,
                 rollout_score=None, decision="hold",
                 capability_scores=None,
                 override_reason=""):
        if not candidate_id:
            raise ValueError("candidate_id is required")
        if decision not in DECISIONS:
            raise ValueError(
                "decision must be one of %r"
                % (DECISIONS,))
        self.candidate_id = candidate_id
        self.screen_score = _check_score(
            "screen_score", screen_score)
        self.rollout_score = _check_score(
            "rollout_score", rollout_score)
        self.decision = decision
        self.capability_scores = {}
        for name, value in (
                capability_scores or {}).items():
            self.capability_scores[name] = (
                _check_score(
                    "capability score", value))
        self.override_reason = override_reason or ""


class ScreeningRun(object):
    """One screening decision over a candidate pool.

    required_capabilities are the capabilities the
    role or gate demands. screened_capabilities are
    the ones the screen actually evidenced; required
    minus screened is the blind-spot declaration.
    pass_threshold is the rollout score a candidate
    must reach to pass, used to call false rejects
    and false advances. capability_floor, when set,
    is the minimum per-capability screen score an
    advancing candidate must clear on every screened
    capability. screen_cost and rollout_cost are the
    per-candidate costs in shared units;
    claimed_compute_saving is the saving multiple
    claimed for the screen. turns_scored_fraction is
    the share of trajectory turns the screen scored.
    """

    def __init__(self, name, candidates,
                 required_capabilities=(),
                 screened_capabilities=(),
                 pass_threshold=None,
                 capability_floor=None,
                 screen_cost=None, rollout_cost=None,
                 claimed_compute_saving=None,
                 turns_scored_fraction=None,
                 arm="", system="", corpus="",
                 synthetic=False):
        candidates = tuple(candidates)
        ids = [c.candidate_id for c in candidates]
        if len(set(ids)) != len(ids):
            raise ValueError(
                "candidate_id values must be unique")
        for label, value in (
                ("screen_cost", screen_cost),
                ("rollout_cost", rollout_cost),
                ("claimed_compute_saving",
                 claimed_compute_saving)):
            if value is not None and value <= 0:
                raise ValueError(
                    "%s must be > 0" % label)
        if (turns_scored_fraction is not None
                and not 0.0 <= turns_scored_fraction
                <= 1.0):
            raise ValueError(
                "turns_scored_fraction must be "
                "in [0, 1]")
        self.name = name
        self.candidates = candidates
        self.required_capabilities = tuple(
            required_capabilities)
        self.screened_capabilities = tuple(
            screened_capabilities)
        self.pass_threshold = _check_score(
            "pass_threshold", pass_threshold)
        self.capability_floor = _check_score(
            "capability_floor", capability_floor)
        self.screen_cost = screen_cost
        self.rollout_cost = rollout_cost
        self.claimed_compute_saving = (
            claimed_compute_saving)
        self.turns_scored_fraction = (
            turns_scored_fraction)
        self.arm = arm
        self.system = system
        self.corpus = corpus
        self.synthetic = bool(synthetic)


def _ranks(values):
    # Average ranks, ties shared, highest value
    # rank 1. Deterministic.
    order = sorted(range(len(values)),
                   key=lambda i: -values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while (j + 1 < len(order)
               and values[order[j + 1]]
               == values[order[i]]):
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def _spearman(pairs):
    if len(pairs) < 3:
        return None
    xs = _ranks([p[0] for p in pairs])
    ys = _ranks([p[1] for p in pairs])
    n = float(len(pairs))
    mx = sum(xs) / n
    my = sum(ys) / n
    cov = sum((x - mx) * (y - my)
              for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx <= 0 or vy <= 0:
        return None
    return cov / math.sqrt(vx * vy)


def _kendall(pairs):
    concordant = discordant = 0
    for i in range(len(pairs)):
        for j in range(i + 1, len(pairs)):
            dx = pairs[i][0] - pairs[j][0]
            dy = pairs[i][1] - pairs[j][1]
            if dx == 0 or dy == 0:
                continue
            if (dx > 0) == (dy > 0):
                concordant += 1
            else:
                discordant += 1
    total = concordant + discordant
    if not total:
        return None, concordant, discordant
    return ((concordant - discordant)
            / float(total), concordant, discordant)


def _rate(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def audit_run(run):
    cands = run.candidates
    total = len(cands)
    advanced = [c for c in cands
                if c.decision == "advance"]
    held = [c for c in cands if c.decision == "hold"]
    rejected = [c for c in cands
                if c.decision == "reject"]
    paired = [c for c in cands
              if c.screen_score is not None
              and c.rollout_score is not None]
    pairs = [(c.screen_score, c.rollout_score)
             for c in paired]
    spearman = _spearman(pairs)
    kendall, concordant, discordant = _kendall(pairs)

    # Top-k overlap: the k candidates the screen
    # ranks highest against the k rollout ranks
    # highest, k = number advanced, over paired
    # candidates only.
    top_k_overlap = None
    if paired and advanced:
        k = min(len(advanced), len(paired))
        screen_top = set(
            c.candidate_id for c in sorted(
                paired,
                key=lambda c: (-c.screen_score,
                               c.candidate_id))[:k])
        rollout_top = set(
            c.candidate_id for c in sorted(
                paired,
                key=lambda c: (-c.rollout_score,
                               c.candidate_id))[:k])
        top_k_overlap = len(
            screen_top & rollout_top) / float(k)

    threshold = run.pass_threshold
    false_rejects = []
    false_advances = []
    if threshold is not None:
        false_rejects = [
            c for c in rejected
            if c.rollout_score is not None
            and c.rollout_score >= threshold]
        false_advances = [
            c for c in advanced
            if c.rollout_score is not None
            and c.rollout_score < threshold]
    validated_rejects = [
        c for c in rejected
        if c.rollout_score is not None]
    reject_validation = _rate(
        len(validated_rejects), len(rejected))

    blind_spots = tuple(
        cap for cap in run.required_capabilities
        if cap not in run.screened_capabilities)
    # Per-candidate blind spots: a screened
    # capability with no score for an advancing or
    # rejected candidate was not evidenced for them.
    unevidenced = []
    for c in advanced + rejected:
        missing = [
            cap for cap in run.screened_capabilities
            if c.capability_scores.get(cap) is None]
        if missing and run.screened_capabilities:
            unevidenced.append(c.candidate_id)

    below_floor = []
    if run.capability_floor is not None:
        for c in advanced:
            weak = [
                cap for cap, value
                in c.capability_scores.items()
                if value is not None
                and value < run.capability_floor]
            if weak:
                below_floor.append(c.candidate_id)

    # Cutoff margin: weakest advance minus strongest
    # reject on screen score. Negative means the
    # decision inverted screen rank.
    cutoff_margin = None
    adv_scores = [c.screen_score for c in advanced
                  if c.screen_score is not None]
    rej_scores = [c.screen_score for c in rejected
                  if c.screen_score is not None]
    if adv_scores and rej_scores:
        cutoff_margin = min(adv_scores) - max(
            rej_scores)
    inversions = []
    for a in advanced:
        for r in rejected:
            if (a.screen_score is not None
                    and r.screen_score is not None
                    and a.screen_score < r.screen_score
                    and not a.override_reason
                    and not r.override_reason):
                inversions.append(
                    (a.candidate_id, r.candidate_id))

    no_screen = [c for c in cands
                 if c.screen_score is None
                 and c.decision != "hold"]

    measured_saving = None
    if run.screen_cost and run.rollout_cost:
        measured_saving = (float(run.rollout_cost)
                           / float(run.screen_cost))
    inflated_claim = bool(
        measured_saving is not None
        and run.claimed_compute_saving is not None
        and run.claimed_compute_saving
        > measured_saving * COMPUTE_CLAIM_TOLERANCE)

    flags = []
    if false_rejects:
        flags.append("false_reject")
    if blind_spots and rejected:
        # Rejections were issued while required
        # capabilities went unscreened; no reject can
        # rest on evidence never collected.
        flags.append("blind_spot_rejection")
    elif blind_spots:
        flags.append("blind_spot_capability")
    if (spearman is not None
            and spearman < SPEARMAN_BLOCK_FLOOR):
        flags.append("rank_agreement_below_block")
    elif (spearman is not None
            and spearman < SPEARMAN_REVIEW_FLOOR):
        flags.append("rank_agreement_below_review")
    if false_advances:
        flags.append("false_advance")
    if (cutoff_margin is not None
            and 0.0 <= cutoff_margin
            <= NEAR_TIE_MARGIN and rejected):
        flags.append("near_tie_at_cutoff")
    if inversions:
        flags.append("undocumented_rank_inversion")
    if (reject_validation is not None
            and reject_validation
            < MIN_REJECT_VALIDATION):
        flags.append("rejects_mostly_unvalidated")
    if threshold is None and (advanced or rejected):
        flags.append("no_pass_threshold")
    if no_screen:
        flags.append("decision_without_screen_score")
    if unevidenced:
        flags.append("unevidenced_capability")
    if below_floor:
        flags.append("advance_below_capability_floor")
    if inflated_claim:
        flags.append("inflated_compute_claim")
    if (run.claimed_compute_saving is not None
            and measured_saving is None):
        flags.append("compute_claim_unverifiable")
    if not total:
        flags.append("no_candidates")
    elif total < MIN_CANDIDATES:
        flags.append("small_sample")
    if paired and len(paired) < 3:
        flags.append("too_few_paired_scores")
    if run.synthetic:
        flags.append("synthetic_reference")

    if ({"false_reject", "blind_spot_rejection",
         "rank_agreement_below_block"} & set(flags)):
        verdict = "BLOCK"
    elif ({"blind_spot_capability",
           "rank_agreement_below_review",
           "false_advance", "near_tie_at_cutoff",
           "undocumented_rank_inversion",
           "rejects_mostly_unvalidated",
           "no_pass_threshold",
           "decision_without_screen_score",
           "unevidenced_capability",
           "advance_below_capability_floor",
           "inflated_compute_claim",
           "compute_claim_unverifiable",
           "no_candidates", "small_sample",
           "too_few_paired_scores"}
          & set(flags)):
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "run": run.name,
        "arm": run.arm,
        "system": run.system,
        "corpus": run.corpus,
        "synthetic": run.synthetic,
        "candidates": total,
        "advanced": len(advanced),
        "held": len(held),
        "rejected": len(rejected),
        "paired_scores": len(paired),
        "spearman": spearman,
        "kendall_tau": kendall,
        "concordant_pairs": concordant,
        "discordant_pairs": discordant,
        "top_k_overlap": top_k_overlap,
        "pass_threshold": threshold,
        "false_rejects": [c.candidate_id
                          for c in false_rejects],
        "false_advances": [c.candidate_id
                           for c in false_advances],
        "validated_rejects": len(validated_rejects),
        "reject_validation_coverage":
            reject_validation,
        "blind_spot_capabilities": blind_spots,
        "unevidenced_candidates": unevidenced,
        "advance_below_floor": below_floor,
        "cutoff_margin": cutoff_margin,
        "rank_inversions": inversions,
        "decisions_without_screen_score": [
            c.candidate_id for c in no_screen],
        "measured_compute_saving": measured_saving,
        "claimed_compute_saving":
            run.claimed_compute_saving,
        "turns_scored_fraction":
            run.turns_scored_fraction,
        "flags": tuple(flags),
        "verdict": verdict,
    }


def _delta(run_receipt, base_receipt, key):
    if (run_receipt[key] is None
            or base_receipt[key] is None):
        return None
    return run_receipt[key] - base_receipt[key]


def compare_runs(runs, baseline=None):
    """Screen-versus-screen receipt over one pool.

    The baseline is the run named by baseline, else
    the run whose arm is "exact_rank", else the first
    run. Arms over mismatched candidate counts are an
    invalid comparison: deltas are withheld rather
    than computed across different pools.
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
        exact = [r for r in receipts
                 if r["arm"] == "exact_rank"]
        base = exact[0] if exact else receipts[0]

    flags = []
    mismatched = any(
        r["candidates"] != base["candidates"]
        for r in receipts)
    if mismatched:
        flags.append("mismatched_candidate_counts")
        flags.append("invalid_comparison")
    if len(set(r["corpus"] for r in receipts)) > 1:
        flags.append("corpora_differ")
    if any("false_reject" in r["flags"]
           for r in receipts):
        flags.append("false_reject")
    if any("blind_spot_rejection" in r["flags"]
           for r in receipts):
        flags.append("blind_spot_rejection")

    deltas = {}
    if not mismatched:
        for receipt in receipts:
            if receipt["run"] == base["run"]:
                continue
            deltas[receipt["run"]] = {
                "spearman_delta": _delta(
                    receipt, base, "spearman"),
                "false_reject_delta": (
                    len(receipt["false_rejects"])
                    - len(base["false_rejects"])),
                "false_advance_delta": (
                    len(receipt["false_advances"])
                    - len(base["false_advances"])),
                "reject_validation_delta": _delta(
                    receipt, base,
                    "reject_validation_coverage"),
            }

    # Safest first, BLOCK last. Verdict class ranks
    # first; false rejects, then false advances, then
    # rank agreement order within a class, so a
    # high-correlation screen that rejected a passing
    # candidate ranks below a duller screen that
    # rejected nobody who would have passed.
    verdict_order = {"READY": 0, "REVIEW": 1,
                     "BLOCK": 2}
    ranked = sorted(
        receipts,
        key=lambda r: (
            verdict_order[r["verdict"]],
            len(r["false_rejects"]),
            len(r["false_advances"]),
            -(r["spearman"]
              if r["spearman"] is not None else -1.0),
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
        "ranked_by_screening_safety": [
            r["run"] for r in ranked],
        "safest_run": ranked[0]["run"],
        "blocked_runs": [r["run"] for r in receipts
                         if r["verdict"] == "BLOCK"],
        "flags": tuple(flags),
        "verdict": verdict,
    }


def rank_by_screening_safety(runs=None):
    """Safest screening decision first, BLOCK last."""
    if runs is None:
        runs = REFERENCE_RUNS
    return compare_runs(
        runs)["ranked_by_screening_safety"]


_CAPS = ("tool_use", "planning", "recovery")


def _cand(cid, screen, rollout, decision,
          caps=True, override=""):
    capability_scores = None
    if caps:
        capability_scores = dict(
            (cap, screen) for cap in _CAPS)
    return CandidateRecord(
        cid, screen_score=screen,
        rollout_score=rollout, decision=decision,
        capability_scores=capability_scores,
        override_reason=override)


def _pool(specs):
    return tuple(
        _cand("c%02d" % i, screen, rollout, decision,
              caps=caps)
        for i, (screen, rollout, decision, caps)
        in enumerate(specs))


def _arm(name, arm, candidates, **kwargs):
    kwargs.setdefault("required_capabilities", _CAPS)
    kwargs.setdefault("screened_capabilities", _CAPS)
    kwargs.setdefault("pass_threshold", 0.60)
    kwargs.setdefault("capability_floor", 0.50)
    kwargs.setdefault("screen_cost", 1.0)
    kwargs.setdefault("rollout_cost", 32.0)
    kwargs.setdefault("claimed_compute_saving", 30.0)
    kwargs.setdefault("turns_scored_fraction", 0.108)
    return ScreeningRun(
        name, candidates, arm=arm,
        system="control-system", corpus="control",
        synthetic=True, **kwargs)


# Reference arms are synthetic controls, labelled as
# such. They model the shapes the prior art makes
# possible (an exact-rank screen whose rejects all
# validate below threshold; a screen that rejects
# while a required capability was never evidenced; a
# near-tie cutoff that rejects a candidate whose
# rollout passes; an inflated compute claim; rejects
# nobody validated; a scrambled ranking) with round
# scores over one shared synthetic pool of ten
# candidates. They are not paper results and not
# measurements of any system; the reported findings
# live in PRIOR_ART_REGISTRY, not here.
_CLEAN = [
    (0.95, 0.94, "advance", True),
    (0.90, 0.89, "advance", True),
    (0.85, 0.84, "advance", True),
    (0.80, 0.79, "advance", True),
    (0.70, 0.68, "hold", True),
    (0.55, 0.52, "reject", True),
    (0.50, 0.47, "reject", True),
    (0.45, 0.43, "reject", True),
    (0.40, 0.38, "reject", True),
    (0.35, 0.33, "reject", True),
]

REFERENCE_RUNS = (
    # Exact-rank shape: screen and rollout agree,
    # every reject validated below threshold, cutoff
    # margin wide, compute claim inside measured.
    # The only READY arm.
    _arm("exact-rank-control", "exact_rank",
         _pool(_CLEAN)),
    # Blind-spot shape: same clean scores, but a
    # required capability was never screened and
    # rejects were issued anyway.
    _arm("blind-spot-control", "blind_spot",
         _pool(_CLEAN),
         required_capabilities=_CAPS + ("safety",)),
    # Near-tie shape: the strongest reject sits 0.01
    # below the weakest advance and its rollout
    # passes. The correlation stays high; the
    # decision is still wrong.
    _arm("near-tie-control", "near_tie",
         _pool([
             (0.95, 0.94, "advance", True),
             (0.90, 0.89, "advance", True),
             (0.85, 0.84, "advance", True),
             (0.80, 0.79, "advance", True),
             (0.79, 0.82, "reject", True),
             (0.55, 0.52, "reject", True),
             (0.50, 0.47, "reject", True),
             (0.45, 0.43, "reject", True),
             (0.40, 0.38, "reject", True),
             (0.35, 0.33, "reject", True),
         ])),
    # Inflated-claim shape: clean decision, claimed
    # saving double the measured saving.
    _arm("inflated-claim-control", "inflated_claim",
         _pool(_CLEAN), claimed_compute_saving=64.0),
    # Unvalidated shape: rejects carry no rollout
    # scores at all, so nobody knows whether the
    # screen rejected a passing candidate.
    _arm("unvalidated-control", "unvalidated",
         _pool([
             (0.95, 0.94, "advance", True),
             (0.90, 0.89, "advance", True),
             (0.85, 0.84, "advance", True),
             (0.80, 0.79, "advance", True),
             (0.70, 0.68, "hold", True),
             (0.55, None, "reject", True),
             (0.50, None, "reject", True),
             (0.45, None, "reject", True),
             (0.40, None, "reject", True),
             (0.35, None, "reject", True),
         ])),
    # Scrambled shape: screen rank barely tracks
    # rollout rank and an advanced candidate fails
    # rollout while a rejected one passes.
    _arm("scrambled-control", "scrambled",
         _pool([
             (0.95, 0.40, "advance", True),
             (0.90, 0.88, "advance", True),
             (0.85, 0.45, "advance", True),
             (0.80, 0.82, "advance", True),
             (0.70, 0.66, "hold", True),
             (0.55, 0.90, "reject", True),
             (0.50, 0.47, "reject", True),
             (0.45, 0.85, "reject", True),
             (0.40, 0.38, "reject", True),
             (0.35, 0.33, "reject", True),
         ])),
)
