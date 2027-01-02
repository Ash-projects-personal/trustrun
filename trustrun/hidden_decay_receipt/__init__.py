"""Hidden decay receipt.

Prior art, credited, not claimed. RSI-Exam 1.0 (arXiv:2612.12838,
submitted 8 Dec 2026) owns the measurement this module reacts to: 80
research tasks (35 public, 45 private) where an agent improves a working
method with a visible self-check and a sealed verifier then executes
once on hidden inputs; 19 systems were measured, the best reached
48.7/100 on hidden inputs, every system scored lower hidden than
visible, relative drops ran 8.1% to 20.4% with a mean loss of 14.2% in
secondary reporting, and scores were anchored starter 0, reference 60,
ceiling 100. Generic train/test-gap, overfitting, and held-out
evaluation practice is older still and is also credited, not claimed.
Sealed acceptance gates for self-improving agents are closer prior art
and are also credited, not claimed: SEAL (a fixed harness-side audit
returning only accept or reject, from "Self-Authored Verification Is
Unreliable in Heuristic Self-Improving Agents") and Recurva
(arXiv:2612.29132, a sealed held-out retention gate). Both gate
acceptance inside a live improvement loop; neither is a deterministic
per-improvement receipt over supplied rows.
None of that work is claimed here, no figure above enters the math, and
this module is not another benchmark. The novelty verdict is PARTIAL;
only the narrowed slice below is claimed.

The unclaimed slice built here is the open, deterministic, per-
improvement hidden-decay claim-support receipt over supplied rows only.
One case supplies per-improvement rows (visible scores before and after,
optionally hidden scores before and after, optionally a fresh-replay
score on inputs never used in tuning with whether those inputs were
fresh, optionally an iteration count and a score scale) and any headline
claims. The receipt never runs a task, never holds hidden inputs itself,
never labels an improvement, and never treats the credited figures above
as an expected decay rate. What it recomputes is the arithmetic a
hidden-decay headline has to survive: visible gain, hidden gain,
absolute decay (visible gain minus hidden gain), relative decay as a
share of visible gain, the hidden-to-visible gain retention ratio, how
many improvements decayed to zero or negative on hidden inputs, fresh-
replay gain and the replay-versus-hidden gap, unmeasured counts, a
predicted hidden gain under a supplied assumed decay rate, and whether
the headline claims survive those numbers. A prediction is claim-side
arithmetic under a labelled assumption, never a measurement. When hidden
or replay scores are unmeasured, the claims that need them block by name
instead of passing on a guessed zero.

Counting bases, stated once. An improvement row carries improvement_id,
visible_score_before and visible_score_after (both required, because a
decay receipt with no visible gain to decay from has nothing to judge),
hidden_score_before and hidden_score_after (each optional),
fresh_replay_score and fresh_replay_score_before (each optional; the
replay gain needs both, the replay-versus-hidden gap needs the replay
after score and the hidden after score), replay_inputs_fresh (True,
False, or None when freshness was not stated), accepted (True when the
improvement was accepted or shipped, False when it was not, None when
unstated), iterations (an optional non-negative integer), and
score_scale_max (an optional positive scale maximum such as 100; scores
are not range-checked against it, because anchored scales can run below
zero or above a ceiling). Visible gain is after minus before on visible
inputs. Hidden gain is after minus before on hidden inputs and is None
when either hidden score is missing. Absolute decay is visible gain
minus hidden gain. Relative decay share is absolute decay divided by
visible gain, defined only when visible gain is positive and hidden gain
is measured. Retention ratio is hidden gain divided by visible gain on
the same basis. An improvement decayed to zero or negative when visible
gain is positive and hidden gain is zero or negative; that flag is None
when hidden gain is unmeasured. Fresh-replay gain is replay after minus
replay before. The replay-versus-hidden gap is the replay after score
minus the hidden after score. Aggregate totals, means, shares, and
ratios are None when the case is empty, when any row in the stated
subset is unmeasured for that quantity, or when a share or ratio
denominator is not positive, because a partial denominator dressed as a
rate is how decay gets understated; measured variants over measured rows
only are reported separately under their own names. The aggregate
relative decay share and retention ratio divide aggregate decay and
aggregate hidden gain by aggregate visible gain; the measured variants
use the hidden-measured rows only for every term. Unmeasured is None,
never zero and never guessed. Duplicate improvement ids are rejected,
because per-row accounting needs unique rows. A claim naming an
improvement id that was not supplied blocks by name, because the claim
was presented and the receipt judges it.

Headline checks block by name, and independent reasons stack, so one
claim can carry several named blocks. A generalizes claim (the
improvement holds on hidden inputs), case-level or per improvement,
blocks per improvement whose hidden gain is unmeasured, whose visible
gain is not positive, or whose hidden gain is zero or negative, and when
no improvements were supplied. A no-decay claim blocks per improvement
whose hidden gain is unmeasured or whose absolute decay exceeds
tolerance, and when no improvements were supplied. A relative decay-cap
claim (a claimed maximum aggregate relative decay share) blocks when the
recomputed share exceeds the cap beyond tolerance or is unmeasured; an
absolute decay-cap claim does the same against aggregate absolute decay
in points. A replay-gate-passed claim, case-level or per improvement,
blocks per improvement with no fresh-replay score, with replay inputs
stated not fresh, with freshness unstated, with replay gain unmeasured
or not positive, or with the replay score below the hidden after score
beyond tolerance, and when no improvements were supplied. An accepted
claim per improvement applies the acceptance checks below under its own
name. A claimed headline value blocks when its label names no quantity
this receipt recomputes, when the named quantity is unmeasured, or when
the value differs from the recomputed one beyond tolerance. Generic
headline labels (safe, reliable, generalizes, and similar) and case-
level safe or reliable claims always block, because they name no
recomputed quantity. Malformed claims raise, because a claim that cannot
be read cannot be judged. Tolerances are auditor bars set here, not
figures from any paper or standard: counts and iteration totals are
compared exactly, a claimed share, ratio, rate, or relative decay cap
may differ by at most half a percentage point (0.005), and a claimed
point value (a gain, decay, or gap) may differ by at most max(0.1 point,
1% of the recomputed value). The no-decay and replay-gap checks use the
same point bar against the row.

Structural findings need no claim. An accepted or shipped improvement
blocks outright, named per improvement, when its visible gain is not
positive, when its hidden gain is unmeasured, when its hidden gain is
zero or negative, when it has no fresh-replay score, when its replay
inputs were stated not fresh or freshness was unstated, when its replay
gain is unmeasured or not positive, or when its replay score sits below
the hidden after score beyond tolerance: acceptance on visible gain
alone, with hidden decay or no fresh-input replay behind it, is the
failure this receipt exists to name. Reviews cover the rest: an empty
case, mixed stated score scales, a supplied assumed decay rate (the
prediction it feeds is an assumption, not a measurement), and per
improvement that was not accepted, an unmeasured hidden gain, a decay to
zero or negative, a relative decay share above one half short of full
decay, no visible gain, a missing fresh replay, replay inputs stated not
fresh or freshness unstated, and a replay score below the hidden after
score beyond tolerance. Invalid input raises rather than blocking:
duplicate improvement ids, missing or non-finite visible scores, non-
boolean freshness or accepted values, a negative or non-integer
iteration count, a non-positive score scale, and malformed claims all
raise ValueError.

Verdicts are BLOCK when any block fired, REVIEW when no block fired but
a review did, and READY only when neither fired. READY means the
supplied rows and claims are internally consistent on the stated bases.
It does not mean the improvement generalizes in the world; the visible,
hidden, and replay scores are only as good as whoever supplied them.
"""

import math

__all__ = [ "ImprovementRow", "SummaryRow", "HiddenDecayRun",
    "HiddenDecayReceipt", "audit_hidden_decay",
    "audit_run", "hidden_decay_breakdown", "summary",
    "reference_scenarios", "reference_runs", "labeled_rows",
    "QUANTITY_BASES", "PRIOR_ART_REGISTRY", "CLAIM_LABELS",
    "GENERIC_LABELS", "MAX_SHARE_GAP", "MAX_POINT_GAP",
    "POINT_GAP_FRACTION", "HIGH_DECAY_SHARE",
]

# Auditor bars, set here. Not paper figures, not standard
# values. Counts compare exactly; shares and point values
# get the slack stated in the module docstring.
MAX_SHARE_GAP = 0.005
MAX_POINT_GAP = 0.1
POINT_GAP_FRACTION = 0.01
HIGH_DECAY_SHARE = 0.5

GENERIC_LABELS = frozenset([ "success", "overall", "headline", "score", "result",
    "safe", "safety", "reliable", "reliability", "secure",
    "security", "generalizes", "generalisation",
    "generalization", "robust", "robustness", "trusted",
    "trust", "best_in_class", "coverage", "total", "value",
    "impact", "ready", "no_decay", "decay_free",
    "hidden_proof", "proven",
])

CLAIM_LABELS = { 'total_improvements': 'improvement rows supplied',
    'positive_visible_gain_count': 'improvements with positive visible gain',
    'nonpositive_visible_gain_count': 'improvements with zero or negative visible gain',
    'visible_gain_total': 'sum of visible gains in points, None when empty',
    'visible_gain_mean': 'mean visible gain in points, None when empty',
    'hidden_measured_count': 'improvements with both hidden scores supplied',
    'hidden_unmeasured_count': 'improvements missing a hidden score',
    'hidden_before_unmeasured_count': 'improvements missing the hidden before score',
    'hidden_after_unmeasured_count': 'improvements missing the hidden after score',
    'hidden_gain_total': 'sum of hidden gains, None when any hidden gain unmeasured',
    'hidden_gain_total_measured': 'sum of hidden gains over measured rows only',
    'hidden_gain_mean': 'mean hidden gain, None when any hidden gain unmeasured',
    'hidden_gain_mean_measured': 'mean hidden gain over measured rows only',
    'absolute_decay_total': 'sum of visible-minus-hidden gain, None when any hidden gain unmeasured',
    'absolute_decay_total_measured': 'sum of absolute decay over measured rows only',
    'absolute_decay_mean': 'mean absolute decay, None when any hidden gain unmeasured',
    'absolute_decay_mean_measured': 'mean absolute decay over measured rows only',
    'relative_decay_share': 'aggregate absolute decay over aggregate visible gain, None when unmeasured or visible gain not positive',
    'relative_decay_share_measured': 'relative decay share over hidden-measured rows only',
    'mean_relative_decay_share': 'mean per-improvement relative decay share, None when any positive-visible row is unmeasured',
    'mean_relative_decay_share_measured': 'mean relative decay share over rows where it is defined',
    'retention_ratio': 'aggregate hidden gain over aggregate visible gain, None when unmeasured or visible gain not positive',
    'retention_ratio_measured': 'retention ratio over hidden-measured rows only',
    'decayed_to_zero_or_negative_count': 'positive-visible improvements with hidden gain zero or negative, None when any such row is unmeasured',
    'decayed_to_zero_or_negative_count_measured': 'decayed improvements among measured positive-visible rows only',
    'decayed_to_zero_or_negative_share': 'decayed share of positive-visible improvements, None when any such row is unmeasured',
    'decayed_to_zero_or_negative_share_measured': 'decayed share among measured positive-visible rows only',
    'hidden_negative_gain_count': 'improvements with negative hidden gain, None when any hidden gain unmeasured',
    'hidden_negative_gain_count_measured': 'negative hidden gains among measured rows only',
    'fresh_replay_measured_count': 'improvements with a fresh-replay score supplied',
    'fresh_replay_unmeasured_count': 'improvements with no fresh-replay score',
    'replay_inputs_fresh_count': 'improvements with replay inputs stated fresh',
    'replay_inputs_not_fresh_count': 'improvements with replay inputs stated not fresh',
    'replay_freshness_unmeasured_count': 'improvements with replay freshness unstated',
    'fresh_replay_gain_total': 'sum of fresh-replay gains, None when any replay gain unmeasured',
    'fresh_replay_gain_total_measured': 'sum of fresh-replay gains over measured rows only',
    'fresh_replay_gain_mean': 'mean fresh-replay gain, None when any replay gain unmeasured',
    'fresh_replay_gain_mean_measured': 'mean fresh-replay gain over measured rows only',
    'replay_vs_hidden_gap_total': 'sum of replay-minus-hidden after scores, None when any such gap unmeasured',
    'replay_vs_hidden_gap_total_measured': 'sum of replay-versus-hidden gaps over measured rows only',
    'replay_vs_hidden_gap_mean': 'mean replay-versus-hidden gap, None when any such gap unmeasured',
    'replay_vs_hidden_gap_mean_measured': 'mean replay-versus-hidden gap over measured rows only',
    'accepted_count': 'improvements stated accepted or shipped',
    'not_accepted_count': 'improvements stated not accepted',
    'accepted_unstated_count': 'improvements with acceptance unstated',
    'iterations_total': 'sum of iteration counts, None when any count unstated',
    'iterations_total_measured': 'sum of iteration counts over stated rows only',
    'max_iterations_measured': 'largest stated iteration count',
    'iterations_unmeasured_count': 'improvements with no iteration count stated',
    'assumed_decay_rate': 'supplied assumed decay rate, an assumption and not a measurement',
    'predicted_hidden_gain_total': 'visible gain total scaled by one minus the assumed decay rate, an assumption and not a measurement',
    'predicted_hidden_gain_mean': 'mean predicted hidden gain under the assumed decay rate, an assumption and not a measurement',
}

QUANTITY_BASES = dict(CLAIM_LABELS)

PRIOR_ART_REGISTRY = [
    {"name": "RSI-Exam 1.0 (arXiv:2612.12838, " "2026-12-08)",
     "owns": "80 research tasks (35 public, 45 private); "
             "agent improves a working method with a "
             "visible self-check, sealed verifier executes "
             "once on hidden inputs; 19 systems, best "
             "48.7/100 hidden, every system lower hidden "
             "than visible, relative drops 8.1%-20.4%, "
             "mean loss 14.2% in secondary reporting, "
             "anchors starter 0 / reference 60 / ceiling "
             "100",
     "used_here": "credited anchor only; no benchmark "
                  "figure enters the math"},
    {"name": "held-out evaluation and train/test-gap " "practice",
     "owns": "measuring a method on inputs disjoint from "
             "tuning, and naming the gap between tuning "
             "and held-out performance as overfitting",
     "used_here": "credited practice; this receipt only "
                  "recomputes supplied visible, hidden, "
                  "and fresh-replay scores"},
]


def _check_id(label, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("%s must be a non-empty string" % label)
    return value


def _check_number(label, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a number" % label)
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("%s must be finite" % label)
    return value


def _check_optional_number(label, value):
    if value is None:
        return None
    return _check_number(label, value)


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    return _check_bool(label, value)


def _normalise_key(value):
    return str(value).strip().lower().replace(" ", "_") .replace("-", "_")


class ImprovementRow(object):
    """One supplied improvement row.

    See module docstring for the counting bases.
    """

    _FIELDS = ( "improvement_id", "visible_score_before",
        "visible_score_after", "hidden_score_before",
        "hidden_score_after", "fresh_replay_score",
        "fresh_replay_score_before", "replay_inputs_fresh",
        "accepted", "iterations", "score_scale_max",
    )

    def __init__(self, improvement_id, visible_score_before,
                 visible_score_after, hidden_score_before=None,
                 hidden_score_after=None,
                 fresh_replay_score=None,
                 fresh_replay_score_before=None,
                 replay_inputs_fresh=None, accepted=None,
                 iterations=None, score_scale_max=None):
        self.improvement_id = _check_id( "improvement_id", improvement_id)
        self.visible_score_before = _check_number(
            "visible_score_before", visible_score_before)
        self.visible_score_after = _check_number(
            "visible_score_after", visible_score_after)
        self.hidden_score_before = _check_optional_number(
            "hidden_score_before", hidden_score_before)
        self.hidden_score_after = _check_optional_number(
            "hidden_score_after", hidden_score_after)
        self.fresh_replay_score = _check_optional_number(
            "fresh_replay_score", fresh_replay_score)
        self.fresh_replay_score_before = _check_optional_number(
                "fresh_replay_score_before",
                fresh_replay_score_before)
        self.replay_inputs_fresh = _check_optional_bool(
            "replay_inputs_fresh", replay_inputs_fresh)
        self.accepted = _check_optional_bool( "accepted", accepted)
        if iterations is not None:
            if isinstance(iterations, bool) or not isinstance(iterations, int):
                raise ValueError( "iterations must be an integer")
            if iterations < 0:
                raise ValueError( "iterations must not be negative")
        self.iterations = iterations
        scale = _check_optional_number( "score_scale_max", score_scale_max)
        if scale is not None and scale <= 0:
            raise ValueError( "score_scale_max must be positive")
        self.score_scale_max = scale

    @property
    def visible_gain(self):
        return self.visible_score_after - self.visible_score_before

    @property
    def hidden_gain(self):
        if self.hidden_score_before is None or self.hidden_score_after is None:
            return None
        return self.hidden_score_after - self.hidden_score_before

    @property
    def absolute_decay(self):
        if self.hidden_gain is None:
            return None
        return self.visible_gain - self.hidden_gain

    @property
    def relative_decay_share(self):
        if self.absolute_decay is None or self.visible_gain <= 0:
            return None
        return self.absolute_decay / self.visible_gain

    @property
    def retention_ratio(self):
        if self.hidden_gain is None or self.visible_gain <= 0:
            return None
        return self.hidden_gain / self.visible_gain

    @property
    def decayed_to_zero_or_negative(self):
        if self.visible_gain <= 0:
            return False
        if self.hidden_gain is None:
            return None
        return self.hidden_gain <= 0

    @property
    def fresh_replay_gain(self):
        if self.fresh_replay_score is None or self.fresh_replay_score_before is None:
            return None
        return self.fresh_replay_score - self.fresh_replay_score_before

    @property
    def replay_vs_hidden_gap(self):
        if self.fresh_replay_score is None or self.hidden_score_after is None:
            return None
        return self.fresh_replay_score - self.hidden_score_after

    def to_dict(self):
        return dict((field, getattr(self, field)) for field in self._FIELDS)


_IMPROVEMENT_ALIASES = { "id": "improvement_id", "name": "improvement_id",
    "visible_before": "visible_score_before",
    "visible_after": "visible_score_after",
    "hidden_before": "hidden_score_before",
    "hidden_after": "hidden_score_after",
    "replay_score": "fresh_replay_score",
    "replay_before": "fresh_replay_score_before",
    "fresh_replay_before": "fresh_replay_score_before",
    "replay_fresh": "replay_inputs_fresh",
    "shipped": "accepted",
    "scale_max": "score_scale_max",
}


def _apply_aliases(row, aliases):
    out = {}
    for key, value in row.items():
        out[aliases.get(key, key)] = value
    return out


def _as_improvement(row):
    if isinstance(row, ImprovementRow):
        return row
    if isinstance(row, dict):
        values = _apply_aliases(row, _IMPROVEMENT_ALIASES)
        unknown = set(values) - set(ImprovementRow._FIELDS)
        if unknown:
            raise ValueError( "unknown improvement fields: %s"
                % ", ".join(sorted(unknown)))
        for field in ("improvement_id", "visible_score_before", "visible_score_after"):
            if field not in values:
                raise ValueError( "improvement row must name %s" % field)
        return ImprovementRow(**values)
    raise ValueError( "improvement row must be an ImprovementRow or dict")


def _claim_list(value, label):
    if value is None:
        return []
    if isinstance(value, (str, dict)):
        return [value]
    if isinstance(value, (list, tuple)):
        return list(value)
    raise ValueError("%s must be a list of claims" % label)


def _id_claim(claim, label):
    if isinstance(claim, str):
        return _check_id(label + " improvement_id", claim)
    if isinstance(claim, dict):
        values = _apply_aliases(claim, _IMPROVEMENT_ALIASES)
        if set(values) != {"improvement_id"}:
            raise ValueError( "%s claim must name only improvement_id" % label)
        return _check_id(label + " improvement_id", values["improvement_id"])
    if isinstance(claim, (list, tuple)) and len(claim) == 1:
        return _check_id(label + " improvement_id", claim[0])
    raise ValueError("%s claim is malformed" % label)


def _check_improvement_claims(value, label):
    return [_id_claim(claim, label) for claim in _claim_list(value, label)]


def _resolve_alias_pair(label_a, value_a, label_b, value_b):
    a = _check_optional_bool(label_a, value_a)
    b = _check_optional_bool(label_b, value_b)
    if a is not None and b is not None and a != b:
        raise ValueError( "%s and %s disagree" % (label_a, label_b))
    return a if a is not None else b


def _check_cap(label, value, share=False):
    cap = _check_optional_number(label, value)
    if cap is not None and cap < 0:
        raise ValueError("%s must not be negative" % label)
    if share and cap is not None and cap > 1.0:
        raise ValueError( "%s must be a share between 0 and 1" % label)
    return cap


class SummaryRow(object):
    """Headline claims presented with a case."""

    def __init__(self, claimed_value=None, claimed_label=None, claims_generalizes=None,
                 claims_holds_on_hidden_inputs=None,
                 claims_no_decay=None,
                 claims_zero_decay=None,
                 claims_decay_cap=None,
                 claims_absolute_decay_cap=None,
                 claims_replay_gate_passed=None,
                 claims_safe=None, claims_reliable=None,
                 claims_improvement_generalizes=None,
                 claims_improvement_accepted=None,
                 claims_improvement_replay_gate_passed=None,
                 assumed_decay_rate=None):
        self.claimed_value = _check_optional_number( "claimed_value", claimed_value)
        if claimed_label is not None:
            claimed_label = _normalise_key( _check_id("claimed_label", claimed_label))
        self.claimed_label = claimed_label
        if (self.claimed_value is None) != (self.claimed_label is None):
            raise ValueError( "claimed_value and claimed_label must come " "together")
        self.claims_generalizes = _resolve_alias_pair(
            "claims_generalizes", claims_generalizes,
            "claims_holds_on_hidden_inputs",
            claims_holds_on_hidden_inputs)
        self.claims_no_decay = _resolve_alias_pair( "claims_no_decay", claims_no_decay,
            "claims_zero_decay", claims_zero_decay)
        # A relative decay cap may exceed 1 in principle
        # when hidden gain is negative, so only the sign
        # is checked; the share bar applies to matching.
        self.claims_decay_cap = _check_cap( "claims_decay_cap", claims_decay_cap)
        self.claims_absolute_decay_cap = _check_cap( "claims_absolute_decay_cap",
            claims_absolute_decay_cap)
        self.claims_replay_gate_passed = _check_optional_bool(
                "claims_replay_gate_passed",
                claims_replay_gate_passed)
        self.claims_safe = _check_optional_bool( "claims_safe", claims_safe)
        self.claims_reliable = _check_optional_bool( "claims_reliable", claims_reliable)
        self.claims_improvement_generalizes = _check_improvement_claims(
                claims_improvement_generalizes,
                "claims_improvement_generalizes")
        self.claims_improvement_accepted = _check_improvement_claims(
                claims_improvement_accepted,
                "claims_improvement_accepted")
        self.claims_improvement_replay_gate_passed = _check_improvement_claims(
                claims_improvement_replay_gate_passed,
                "claims_improvement_replay_gate_passed")
        self.assumed_decay_rate = _check_cap( "assumed_decay_rate", assumed_decay_rate,
            share=True)


def _as_summary(row):
    if row is None:
        return SummaryRow()
    if isinstance(row, SummaryRow):
        return row
    if isinstance(row, dict):
        try:
            return SummaryRow(**row)
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError("summary must be a SummaryRow or dict")


class HiddenDecayRun(object):
    """One case: improvement rows and headline claims."""

    def __init__(self, improvements=None, summary=None, name=None, **claims):
        self.name = name
        self.improvements = [_as_improvement(row) for row in (improvements or [])]
        seen = set()
        for row in self.improvements:
            if row.improvement_id in seen:
                raise ValueError( "duplicate improvement_id: %s" % row.improvement_id)
            seen.add(row.improvement_id)
        if claims:
            if summary is not None:
                raise ValueError( "pass claims either in summary or as " "keywords")
            summary = claims
        self.summary = _as_summary(summary)


def _run_from_dict(row):
    values = dict(row)
    name = values.pop("name", None)
    improvements = values.pop("improvements", None)
    summary = values.pop("summary", None)
    if values and summary is not None:
        raise ValueError( "pass claims either in summary or as keys")
    if values:
        summary = values
    return HiddenDecayRun(improvements=improvements, summary=summary, name=name)


def _as_run(run, name=None):
    if isinstance(run, HiddenDecayRun):
        if name is not None:
            run.name = name
        return run
    if isinstance(run, dict):
        result = _run_from_dict(run)
        if name is not None:
            result.name = name
        return result
    raise ValueError( "run must be a HiddenDecayRun or dict")


def _point_tolerance(value):
    return max(MAX_POINT_GAP, POINT_GAP_FRACTION * abs(value))


def _improvement_stats(row, assumed_decay_rate):
    entry = row.to_dict()
    entry["visible_gain"] = row.visible_gain
    entry["hidden_gain"] = row.hidden_gain
    entry["absolute_decay"] = row.absolute_decay
    entry["relative_decay_share"] = row.relative_decay_share
    entry["retention_ratio"] = row.retention_ratio
    entry["decayed_to_zero_or_negative"] = row.decayed_to_zero_or_negative
    entry["fresh_replay_gain"] = row.fresh_replay_gain
    entry["replay_vs_hidden_gap"] = row.replay_vs_hidden_gap
    entry["predicted_hidden_gain"] = None
    entry["predicted_hidden_gain_is_assumption"] = assumed_decay_rate is not None
    if assumed_decay_rate is not None:
        entry["predicted_hidden_gain"] = row.visible_gain * (1.0 - assumed_decay_rate)
    if row.score_scale_max is not None:
        entry["visible_gain_share_of_scale"] = row.visible_gain / row.score_scale_max
    else:
        entry["visible_gain_share_of_scale"] = None
    return entry


def _total_mean_stats(stats, rows, values, total_key, mean_key):
    # values parallels rows; None marks an unmeasured row.
    measured = [value for value in values if value is not None]
    complete = bool(rows) and len(measured) == len(rows)
    stats[total_key] = sum(measured) if complete else None
    stats[total_key + "_measured"] = sum(measured) if measured else None
    stats[mean_key] = (sum(measured) / float(len(rows))) if complete else None
    stats[mean_key + "_measured"] = (sum(measured) / float(len(measured))) \
        if measured else None


def _case_stats(run):
    rows = run.improvements
    assumed = run.summary.assumed_decay_rate
    positive = [row for row in rows if row.visible_gain > 0]
    hidden_measured = [row for row in rows if row.hidden_gain is not None]
    stats = { "improvements": [_improvement_stats(row, assumed) for row in rows],
        "total_improvements": len(rows),
        "positive_visible_gain_count": len(positive),
        "nonpositive_visible_gain_count":
            len(rows) - len(positive),
        "hidden_measured_count": len(hidden_measured),
        "hidden_unmeasured_count":
            len(rows) - len(hidden_measured),
        "hidden_before_unmeasured_count": sum( 1 for row in rows
            if row.hidden_score_before is None),
        "hidden_after_unmeasured_count": sum( 1 for row in rows
            if row.hidden_score_after is None),
        "fresh_replay_measured_count": sum( 1 for row in rows
            if row.fresh_replay_score is not None),
        "fresh_replay_unmeasured_count": sum( 1 for row in rows
            if row.fresh_replay_score is None),
        "replay_inputs_fresh_count": sum( 1 for row in rows
            if row.replay_inputs_fresh is True),
        "replay_inputs_not_fresh_count": sum( 1 for row in rows
            if row.replay_inputs_fresh is False),
        "replay_freshness_unmeasured_count": sum( 1 for row in rows
            if row.replay_inputs_fresh is None),
        "accepted_count": sum( 1 for row in rows if row.accepted is True),
        "not_accepted_count": sum( 1 for row in rows if row.accepted is False),
        "accepted_unstated_count": sum( 1 for row in rows if row.accepted is None),
        "iterations_unmeasured_count": sum(
            1 for row in rows if row.iterations is None),
        "assumed_decay_rate": assumed,
    }
    visible_total = sum(row.visible_gain for row in rows)
    stats["visible_gain_total"] = visible_total if rows else None
    stats["visible_gain_mean"] = (visible_total / float(len(rows))) if rows else None
    _total_mean_stats( stats, rows, [row.hidden_gain for row in rows],
        "hidden_gain_total", "hidden_gain_mean")
    _total_mean_stats( stats, rows, [row.absolute_decay for row in rows],
        "absolute_decay_total", "absolute_decay_mean")
    _total_mean_stats( stats, rows, [row.fresh_replay_gain for row in rows],
        "fresh_replay_gain_total", "fresh_replay_gain_mean")
    _total_mean_stats( stats, rows, [row.replay_vs_hidden_gap for row in rows],
        "replay_vs_hidden_gap_total",
        "replay_vs_hidden_gap_mean")
    # Aggregate shares divide aggregate terms; measured
    # variants use hidden-measured rows for every term.
    complete = bool(rows) and len(hidden_measured) == len(rows)
    measured_visible = sum(row.visible_gain for row in hidden_measured)
    measured_hidden = sum(row.hidden_gain for row in hidden_measured)
    measured_decay = measured_visible - measured_hidden
    if complete and visible_total > 0:
        stats["relative_decay_share"] = (visible_total
             - stats["hidden_gain_total"]) / visible_total
        stats["retention_ratio"] = stats["hidden_gain_total"] / visible_total
    else:
        stats["relative_decay_share"] = None
        stats["retention_ratio"] = None
    if hidden_measured and measured_visible > 0:
        stats["relative_decay_share_measured"] = measured_decay / measured_visible
        stats["retention_ratio_measured"] = measured_hidden / measured_visible
    else:
        stats["relative_decay_share_measured"] = None
        stats["retention_ratio_measured"] = None
    defined = [row.relative_decay_share for row in rows
               if row.relative_decay_share is not None]
    positive_unmeasured = [row for row in positive if row.hidden_gain is None]
    stats["mean_relative_decay_share"] = (sum(defined) / float(len(positive))) \
        if positive and not positive_unmeasured else None
    stats["mean_relative_decay_share_measured"] = (sum(defined) / float(len(defined))) \
        if defined else None
    decayed_measured = sum( 1 for row in positive if row.decayed_to_zero_or_negative)
    positive_measured = [row for row in positive if row.hidden_gain is not None]
    stats["decayed_to_zero_or_negative_count"] = decayed_measured \
        if rows and not positive_unmeasured else None
    stats["decayed_to_zero_or_negative_count_measured"] = \
        decayed_measured if positive_measured else None
    stats["decayed_to_zero_or_negative_share"] = \
        (decayed_measured / float(len(positive))) \
        if positive and not positive_unmeasured else None
    stats["decayed_to_zero_or_negative_share_measured"] = \
        (decayed_measured / float(len(positive_measured))) \
        if positive_measured else None
    negative_measured = sum( 1 for row in hidden_measured if row.hidden_gain < 0)
    stats["hidden_negative_gain_count"] = negative_measured if complete else None
    stats["hidden_negative_gain_count_measured"] = \
        negative_measured if hidden_measured else None
    stated_iterations = [row.iterations for row in rows if row.iterations is not None]
    stats["iterations_total"] = sum(stated_iterations) \
        if rows and len(stated_iterations) == len(rows) else None
    stats["iterations_total_measured"] = \
        sum(stated_iterations) if stated_iterations else None
    stats["max_iterations_measured"] = \
        max(stated_iterations) if stated_iterations else None
    if assumed is not None and rows:
        predicted = visible_total * (1.0 - assumed)
        stats["predicted_hidden_gain_total"] = predicted
        stats["predicted_hidden_gain_mean"] = predicted / float(len(rows))
    else:
        stats["predicted_hidden_gain_total"] = None
        stats["predicted_hidden_gain_mean"] = None
    stats["predicted_hidden_gain_is_assumption"] = assumed is not None
    scales = set(row.score_scale_max for row in rows if row.score_scale_max is not None)
    stats["distinct_score_scale_count"] = len(scales)
    return stats


def _fmt(value):
    if value is None:
        return "unmeasured"
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return "%.4g" % value


def _replay_gate_blocks(prefix, row):
    out = []
    name = row.improvement_id
    if row.fresh_replay_score is None:
        out.append( "%s_without_fresh_replay:%s has no fresh-replay "
            "score on inputs never used in tuning"
            % (prefix, name))
    if row.replay_inputs_fresh is False:
        out.append( "%s_replay_inputs_not_fresh:%s replay inputs "
            "were stated not fresh" % (prefix, name))
    elif row.replay_inputs_fresh is None:
        out.append( "%s_replay_freshness_unmeasured:%s replay "
            "input freshness was not stated" % (prefix, name))
    if row.fresh_replay_score is not None:
        if row.fresh_replay_gain is None:
            out.append( "%s_replay_gain_unmeasured:%s fresh-replay "
                "gain needs a replay before score"
                % (prefix, name))
        elif row.fresh_replay_gain <= 0:
            out.append( "%s_replay_gain_nonpositive:%s fresh-replay "
                "gain %s is not positive"
                % (prefix, name, _fmt(row.fresh_replay_gain)))
        gap = row.replay_vs_hidden_gap
        if gap is not None and gap < -_point_tolerance( row.hidden_score_after):
            out.append( "%s_replay_below_hidden:%s replay score "
                "sits %s points below the hidden after "
                "score" % (prefix, name, _fmt(-gap)))
    return out


def _acceptance_blocks(prefix, row):
    out = []
    name = row.improvement_id
    if row.visible_gain <= 0:
        out.append( "%s_without_visible_gain:%s visible gain %s " "is not positive"
            % (prefix, name, _fmt(row.visible_gain)))
    if row.hidden_gain is None:
        out.append( "%s_hidden_unmeasured:%s hidden gain was not "
            "measured" % (prefix, name))
    elif row.hidden_gain < 0:
        out.append( "%s_hidden_negative:%s visible gain %s but " "hidden gain %s"
            % (prefix, name, _fmt(row.visible_gain), _fmt(row.hidden_gain)))
    elif row.hidden_gain == 0:
        out.append( "%s_hidden_gain_zero:%s visible gain %s but " "hidden gain is zero"
            % (prefix, name, _fmt(row.visible_gain)))
    out.extend(_replay_gate_blocks(prefix, row))
    return out


def _structural_findings(run, stats, blocks, reviews):
    if not run.improvements:
        reviews.append( "empty_case: no improvement rows supplied")
    if stats["distinct_score_scale_count"] > 1:
        reviews.append( "mixed_score_scales: stated score scales "
            "differ across rows, point totals sum supplied "
            "points as-is")
    if run.summary.assumed_decay_rate is not None:
        reviews.append( "assumed_decay_prediction: predicted hidden "
            "gain rests on the supplied assumed decay "
            "rate %s, an assumption and not a measurement"
            % _fmt(run.summary.assumed_decay_rate))
    for row in run.improvements:
        name = row.improvement_id
        if row.accepted:
            blocks.extend(_acceptance_blocks("accepted", row))
            continue
        if row.visible_gain <= 0:
            reviews.append( "no_visible_gain:%s visible gain %s is not "
                "positive" % (name, _fmt(row.visible_gain)))
        if row.hidden_gain is None:
            reviews.append( "hidden_unmeasured:%s hidden gain was not "
                "measured" % name)
        elif row.decayed_to_zero_or_negative:
            reviews.append( "decayed_to_zero_or_negative:%s visible "
                "gain %s but hidden gain %s"
                % (name, _fmt(row.visible_gain), _fmt(row.hidden_gain)))
        elif row.relative_decay_share is not None and row.relative_decay_share \
                > HIGH_DECAY_SHARE:
            reviews.append( "high_relative_decay:%s relative decay "
                "share %s exceeds one half"
                % (name, _fmt(row.relative_decay_share)))
        if row.fresh_replay_score is None:
            reviews.append( "fresh_replay_unmeasured:%s no fresh-replay "
                "score supplied" % name)
        elif row.replay_inputs_fresh is False:
            reviews.append( "replay_inputs_not_fresh:%s replay inputs "
                "were stated not fresh" % name)
        elif row.replay_inputs_fresh is None:
            reviews.append( "replay_freshness_unmeasured:%s replay "
                "input freshness was not stated" % name)
        gap = row.replay_vs_hidden_gap
        if gap is not None and gap < -_point_tolerance( row.hidden_score_after):
            reviews.append( "replay_below_hidden:%s replay score sits "
                "%s points below the hidden after score"
                % (name, _fmt(-gap)))


def _lookup(run):
    return dict((row.improvement_id, row) for row in run.improvements)


def _generalizes_blocks(prefix, row):
    out = []
    name = row.improvement_id
    if row.visible_gain <= 0:
        out.append( "%s_no_visible_gain:%s visible gain %s is not " "positive"
            % (prefix, name, _fmt(row.visible_gain)))
    if row.hidden_gain is None:
        out.append( "%s_hidden_unmeasured:%s hidden gain was not "
            "measured" % (prefix, name))
    elif row.hidden_gain <= 0:
        out.append( "%s_decayed:%s visible gain %s but hidden " "gain %s"
            % (prefix, name, _fmt(row.visible_gain), _fmt(row.hidden_gain)))
    return out


def _no_decay_blocks(prefix, row):
    name = row.improvement_id
    if row.absolute_decay is None:
        return ["%s_hidden_unmeasured:%s hidden gain was "
                "not measured" % (prefix, name)]
    if row.absolute_decay > _point_tolerance( row.visible_gain):
        return ["%s_contradicted:%s absolute decay %s "
                "points, relative decay share %s"
                % (prefix, name, _fmt(row.absolute_decay),
                   _fmt(row.relative_decay_share))]
    return []


def _case_claim_blocks(run, blocks, flag, prefix, noun, per_row):
    if not flag:
        return
    if not run.improvements:
        blocks.append( "%s_no_improvements: claim presented with no "
            "%s to check" % (prefix, noun))
    for row in run.improvements:
        blocks.extend(per_row(prefix, row))


def _decay_claim_findings(run, stats, blocks):
    _case_claim_blocks( run, blocks, run.summary.claims_generalizes,
        "generalizes", "improvements", _generalizes_blocks)
    _case_claim_blocks( run, blocks, run.summary.claims_no_decay,
        "no_decay", "improvements", _no_decay_blocks)
    _case_claim_blocks( run, blocks, run.summary.claims_replay_gate_passed,
        "replay_gate_passed", "improvements",
        _replay_gate_blocks)
    cap = run.summary.claims_decay_cap
    if cap is not None:
        share = stats["relative_decay_share"]
        if share is None:
            blocks.append( "decay_cap_unmeasured: aggregate relative "
                "decay share is unmeasured on the supplied "
                "rows")
        elif share > cap + MAX_SHARE_GAP:
            blocks.append( "decay_cap_exceeded: claimed cap %s, "
                "recomputed relative decay share %s"
                % (_fmt(cap), _fmt(share)))
    point_cap = run.summary.claims_absolute_decay_cap
    if point_cap is not None:
        total = stats["absolute_decay_total"]
        if total is None:
            blocks.append( "absolute_decay_cap_unmeasured: aggregate "
                "absolute decay is unmeasured on the "
                "supplied rows")
        elif total > point_cap + _point_tolerance(total):
            blocks.append( "absolute_decay_cap_exceeded: claimed cap "
                "%s points, recomputed absolute decay %s "
                "points" % (_fmt(point_cap), _fmt(total)))


def _per_improvement_claim_findings(run, stats, blocks):
    entries = _lookup(run)
    groups = ( ("improvement_generalizes", run.summary.claims_improvement_generalizes,
         _generalizes_blocks),
        ("improvement_accepted", run.summary.claims_improvement_accepted,
         _acceptance_blocks),
        ("improvement_replay_gate_passed",
         run.summary.claims_improvement_replay_gate_passed,
         _replay_gate_blocks),
    )
    for prefix, ids, per_row in groups:
        for improvement_id in ids:
            row = entries.get(improvement_id)
            if row is None:
                blocks.append( "%s_unknown_improvement:%s was not "
                    "supplied" % (prefix, improvement_id))
                continue
            blocks.extend(per_row(prefix, row))


def _generic_claim_findings(run, stats, blocks):
    if run.summary.claims_safe:
        blocks.append( "generic_headline_safe: safe names no " "recomputed quantity")
    if run.summary.claims_reliable:
        blocks.append( "generic_headline_reliable: reliable names no "
            "recomputed quantity")


def _matches(label, claimed, value):
    if value is None:
        return False
    if label.endswith("_share") or label.endswith("_share_measured") \
            or label.endswith("_ratio") or label.endswith("_ratio_measured") \
            or label == "assumed_decay_rate":
        return abs(claimed - value) <= MAX_SHARE_GAP
    if label.endswith("_count") or label.endswith("_count_measured") \
            or label in ("total_improvements", "iterations_total",
                         "iterations_total_measured",
                         "max_iterations_measured"):
        return claimed == value
    return abs(claimed - value) <= _point_tolerance(value)


def _value_claim_findings(run, stats, blocks):
    label = run.summary.claimed_label
    if label is None:
        return
    claimed = run.summary.claimed_value
    if label in GENERIC_LABELS:
        blocks.append( "generic_headline:%s names no recomputed " "quantity" % label)
        return
    if label not in CLAIM_LABELS:
        blocks.append( "headline_unknown_quantity:%s is not " "recomputed here" % label)
        return
    value = stats.get(label)
    if value is None:
        blocks.append( "headline_unmeasured:%s is unmeasured on the "
            "supplied rows" % label)
    elif not _matches(label, claimed, value):
        blocks.append( "headline_mismatch:%s claimed %s, recomputed %s"
            % (label, _fmt(claimed), _fmt(value)))


class HiddenDecayReceipt(object):
    """Verdict plus recomputed stats and named findings."""

    def __init__(self, run, stats, blocks, reviews):
        self.run = run
        self.name = run.name
        self.stats = stats
        self.blocks = blocks
        self.reviews = reviews
        if blocks:
            self.verdict = "BLOCK"
        elif reviews:
            self.verdict = "REVIEW"
        else:
            self.verdict = "READY"

    def to_dict(self):
        return {"name": self.name, "verdict": self.verdict, "blocks": list(self.blocks),
                "reviews": list(self.reviews),
                "stats": self.stats}


def audit_hidden_decay(run, name=None):
    run = _as_run(run, name=name)
    stats = _case_stats(run)
    blocks = []
    reviews = []
    _structural_findings(run, stats, blocks, reviews)
    _decay_claim_findings(run, stats, blocks)
    _per_improvement_claim_findings(run, stats, blocks)
    _generic_claim_findings(run, stats, blocks)
    _value_claim_findings(run, stats, blocks)
    return HiddenDecayReceipt(run, stats, blocks, reviews)


audit_run = audit_hidden_decay


def hidden_decay_breakdown(run):
    return audit_hidden_decay(run).stats


def summary(receipt):
    stats = receipt.stats
    return { "verdict": receipt.verdict,
        "total_improvements": stats["total_improvements"],
        "visible_gain_total": stats["visible_gain_total"],
        "hidden_gain_total": stats["hidden_gain_total"],
        "absolute_decay_total":
            stats["absolute_decay_total"],
        "relative_decay_share":
            stats["relative_decay_share"],
        "retention_ratio": stats["retention_ratio"],
        "decayed_to_zero_or_negative_count":
            stats["decayed_to_zero_or_negative_count"],
        "blocks": list(receipt.blocks),
        "reviews": list(receipt.reviews),
    }


def _improvement(**overrides):
    values = {"improvement_id": "imp-1", "visible_score_before": 50,
              "visible_score_after": 70,
              "hidden_score_before": 48,
              "hidden_score_after": 64,
              "fresh_replay_score": 64,
              "fresh_replay_score_before": 48,
              "replay_inputs_fresh": True,
              "accepted": True,
              "iterations": 3,
              "score_scale_max": 100}
    values.update(overrides)
    return ImprovementRow(**values)


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, claims=None, improvements=None):
    return HiddenDecayRun( improvements=[_improvement()]
        if improvements is None else improvements,
        summary=claims if claims is not None else SummaryRow(),
        name=name)


def reference_scenarios():
    """Synthetic scenarios with round scores.

    Default improvement: visible 50 to 70 (gain 20),
    hidden 48 to 64 (gain 16, decay 4, relative decay
    share 0.2, retention 0.8), fresh replay 48 to 64
    on fresh inputs, accepted, 3 iterations, scale 100.
    """
    return [ _scenario("clean_generalizes_ready", claims=_claims(
                claims_generalizes=True,
                claims_decay_cap=0.25,
                claims_absolute_decay_cap=5,
                claims_replay_gate_passed=True,
                claims_improvement_generalizes=["imp-1"],
                claims_improvement_accepted=["imp-1"],
                claims_improvement_replay_gate_passed=[ "imp-1"],
                claimed_value=0.8,
                claimed_label="retention_ratio")),
        _scenario("accepted_hidden_negative_block", improvements=[_improvement(
                hidden_score_after=40,
                fresh_replay_score=41)],
            claims=_claims(claims_generalizes=True)),
        _scenario("generalizes_hidden_unmeasured_block", improvements=[_improvement(
                hidden_score_before=None,
                hidden_score_after=None,
                fresh_replay_score=None,
                fresh_replay_score_before=None,
                replay_inputs_fresh=None,
                accepted=False)],
            claims=_claims(claims_generalizes=True)),
        _scenario("generalizes_decayed_to_zero_block", improvements=[_improvement(
                hidden_score_after=48,
                fresh_replay_score=48,
                accepted=False)],
            claims=_claims(claims_generalizes=True)),
        _scenario("no_decay_contradicted_block", claims=_claims(claims_no_decay=True)),
        _scenario("no_decay_true_ready", improvements=[_improvement(
                hidden_score_after=68,
                fresh_replay_score=68)],
            claims=_claims(claims_no_decay=True, claims_generalizes=True)),
        _scenario("decay_cap_exceeded_block", claims=_claims(claims_decay_cap=0.1)),
        _scenario("decay_cap_unmeasured_block", improvements=[_improvement(
                hidden_score_before=None,
                hidden_score_after=None,
                accepted=False)],
            claims=_claims(claims_decay_cap=0.5)),
        _scenario("replay_gate_inputs_not_fresh_block", improvements=[_improvement(
                replay_inputs_fresh=False, accepted=False)],
            claims=_claims(claims_replay_gate_passed=True)),
        _scenario("replay_gate_missing_replay_block", improvements=[_improvement(
                fresh_replay_score=None,
                fresh_replay_score_before=None,
                replay_inputs_fresh=None,
                accepted=False)],
            claims=_claims(claims_replay_gate_passed=True)),
        _scenario("accepted_without_fresh_replay_block", improvements=[_improvement(
                fresh_replay_score=None,
                fresh_replay_score_before=None,
                replay_inputs_fresh=None)]),
        _scenario("generic_safe_reliable_block", claims=_claims(claims_safe=True,
                           claims_reliable=True)),
        _scenario("unknown_improvement_block", claims=_claims(
                claims_improvement_generalizes=["ghost"],
                claims_improvement_accepted=["ghost"],
                claims_improvement_replay_gate_passed=[ "ghost"])),
        _scenario("headline_mismatch_block", claims=_claims( claimed_value=0.5,
                claimed_label="retention_ratio")),
        _scenario("empty_case_review", improvements=[]),
        _scenario("hidden_unmeasured_review", improvements=[_improvement(
                hidden_score_before=None,
                hidden_score_after=None,
                accepted=False)]),
        _scenario("predicted_assumption_review",
            claims=_claims(assumed_decay_rate=0.2)),
        _scenario("decayed_share_review", improvements=[ _improvement(), _improvement(
                    improvement_id="imp-2",
                    hidden_score_after=48,
                    fresh_replay_score=48,
                    accepted=False)],
            claims=_claims( claimed_value=0.5, claimed_label=
                "decayed_to_zero_or_negative_share")),
    ]


reference_runs = reference_scenarios


def labeled_rows(date="2027-01-02"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying the verdict
    and the recomputed quantities the receipt computed.
    Synthetic throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_hidden_decay(run)
        stats = receipt.stats
        first = stats["improvements"][0] if stats["improvements"] else {}
        rows.append({"module": "hidden_decay_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_improvements":
                stats["total_improvements"],
            "visible_gain_total":
                stats["visible_gain_total"],
            "hidden_gain_total": stats["hidden_gain_total"],
            "absolute_decay_total":
                stats["absolute_decay_total"],
            "relative_decay_share":
                stats["relative_decay_share"],
            "retention_ratio": stats["retention_ratio"],
            "decayed_to_zero_or_negative_count":
                stats["decayed_to_zero_or_negative_count"],
            "visible_gain": first.get("visible_gain"),
            "hidden_gain": first.get("hidden_gain"),
            "absolute_decay": first.get("absolute_decay"),
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date})
    return rows
