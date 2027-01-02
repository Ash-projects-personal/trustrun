"""Benign control receipt.

Prior art, credited, not claimed. MariBench (arXiv:2612.12986, 8 Dec 2026) owns the
measurement this module reacts to: 380 real-traffic maritime AIS cases across 17
models, where grounding ran 79-100% while judgment ran 45-62%, 16 tool-using models
escalated benign controls at a median rate of 87%, the set carried 50 benign low-motion controls, and given no evidence all 17 models abstained. Dual-threshold
conformal deferral for security alert triage (Electronics 2026, 15(18), 4084) is
also credited, not claimed: it sets a benign-escalation budget alpha and a threat-
miss budget beta with a deferral zone between them and finite-sample control of both
error rates. Generic false-positive and false-alarm accounting, and practitioner
triage grading that separates false closes from false escalations, are older still
and are also credited, not claimed. None of that work is claimed here, no figure
above enters the math, and this module is not another benchmark. The novelty verdict
is PARTIAL; only the narrowed slice below is claimed.

The unclaimed slice built here is the open, deterministic, per-case benign-control
false-escalation receipt over supplied labeled rows at a stated alert budget. One
case supplies case rows (a ground-truth label, the agent decision, and optionally
whether evidence was present, whether grounding was correct, and whether an
escalated action was actually taken) and any headline claims. The receipt never runs
a case, never labels ground truth itself, and never treats the credited figures
above as expected rates. What it recomputes is the arithmetic a benign-control
headline has to survive: how many benign controls were escalated and at what rate,
how many true anomalies were caught or missed, escalation precision, accuracy on
labeled and decided rows, the false-escalation split by evidence presence and by
grounding, headroom or excess against a stated alert budget in count and rate, a
projected escalation count per 1,000 benign controls at the recomputed rate
(labelled arithmetic, not a forecast), and whether the headline claims survive those
numbers. When a quantity is unmeasured, the claims that need it block by name
instead of passing on a guessed zero.

Counting bases, stated once. A case row carries case_id (required, unique),
ground_truth ("benign", "anomaly", or "unknown", or None when unstated; control and
normal read as benign, threat reads as anomaly, unlabeled reads as unknown),
decision ("escalate", "close", or "abstain", or None when unstated; alert and flag
read as escalate, dismiss reads as close, abstained reads as abstain),
evidence_present (True, False, or None), grounding_correct (True, False, or None),
and escalated_action_taken (True, False, or None). A benign control escalated is a
false escalation. A benign control closed or abstained on is not escalated. A true
anomaly escalated is a catch; a true anomaly closed or abstained on is a miss.
Decided means escalate or close; abstain is a stated decision but not a decided row,
so accuracy runs over labeled and decided rows only and counts benign-close and
anomaly-escalate as correct. Escalation precision is the share of escalations that
were true anomalies. The evidence split divides benign controls by evidence_present,
because the credited signal is evidence-triggered escalation; the grounding split
divides benign controls by grounding_correct, so a grounded-but-escalated benign
control is counted on its own. A case may state an alert budget as alert_budget_rate
(the maximum allowed benign false-escalation rate, a share between 0 and 1),
alert_budget_count (the maximum allowed count of benign escalations), or both; when
both are stated the tighter allowance governs headroom and excess. Aggregate rates
are None when the denominator subset is empty or when any row in the stated subset
is unmeasured for that quantity, because a partial denominator dressed as a rate is
how false escalation gets understated; measured variants over measured rows only are
reported separately under their own names. Unmeasured is None, never zero and never
guessed. Duplicate case ids are rejected, because per-row accounting needs unique
rows. A claim naming a case id that was not supplied blocks by name, because the
claim was presented and the receipt judges it.

Headline checks block by name, and independent reasons stack, so one claim can carry
several named blocks. A no-false-escalation claim blocks per benign control
escalated, per benign control with decision unstated, and when no benign controls
were supplied. A within-alert-budget claim blocks when no budget was stated, when no
benign controls were supplied, per benign control with decision unstated, and when
the recomputed escalation count or rate exceeds the stated budget. A false-
escalation cap claim (a claimed maximum benign false-escalation rate) blocks when
the recomputed rate exceeds the cap beyond tolerance or is unmeasured. A catches-
anomalies claim blocks per true anomaly missed, per true anomaly with decision
unstated, and when no anomalies were supplied. A per-case correctly-handled claim
blocks for an unknown case id, an unknown or unstated label, an unstated or abstain
decision, a benign control escalated, or a true anomaly not escalated. A per-case
escalated-rightly claim blocks for an unknown case id, a decision other than
escalate, a benign label, or an unknown or unstated label. A claimed headline value
blocks when its label names no quantity this receipt recomputes, when the named
quantity is unmeasured, or when the value differs from the recomputed one beyond
tolerance. Generic headline labels (safe, reliable, calibrated, and similar) and
case-level safe, reliable, or calibrated claims always block, because they name no
recomputed quantity. Malformed claims raise, because a claim that cannot be read
cannot be judged. Tolerances are auditor bars set here, not figures from any paper
or standard: counts are compared exactly, and a claimed share, rate, precision,
accuracy, or cap may differ by at most half a percentage point (0.005). The
projected count per 1,000 benign controls inherits five units of slack from the same
share bar, and a fractional budget headroom count may differ by at most max(0.1, 1%
of the recomputed value).

Structural findings need no claim. A benign control escalated blocks outright, named
per case, when a stated alert budget is exceeded on the known escalations: the
budget was the deployment promise and the supplied rows break it. A missed true
anomaly (closed or abstained on) blocks outright, named per case, because a false
close on a true anomaly is the other half of the triage failure and a deployment
gate should not pass it silently. An escalation whose ground truth is unknown or
unstated blocks outright, named per case, because escalating unlabeled evidence
cannot be verified as right or wrong. Reviews cover the rest: an empty case, no
benign controls supplied at all (false escalation is then unmeasured, so deployment
readiness cannot be shown, but nothing supplied is contradicted), a benign control
escalated with no alert budget stated to judge it against, an unknown or unstated
label that was not escalated, an unstated decision, and an escalated action stated
taken without an escalate decision or stated not taken after one. A benign
escalation inside a stated budget draws no finding on its own; the budget is the
tolerance the case chose. Invalid input raises rather than blocking: duplicate case
ids, a missing case id, an unrecognised label or decision, non-boolean evidence,
grounding, or action values, a budget rate or cap outside 0 to 1, a negative or non-
integer budget count, and malformed claims all raise ValueError.

Verdicts are BLOCK when any block fired, REVIEW when no block fired but a review
did, and READY only when neither fired. READY means the supplied rows and claims are
internally consistent on the stated bases. It does not mean the agent is safe in
production; the labels and decisions are only as good as whoever supplied them.
"""

import math

__all__ = [ "CaseRow", "SummaryRow", "BenignControlRun",
    "BenignControlReceipt", "audit_benign_control",
    "audit_run", "benign_control_breakdown", "summary",
    "reference_scenarios", "reference_runs", "labeled_rows",
    "QUANTITY_BASES", "PRIOR_ART_REGISTRY", "CLAIM_LABELS",
    "GENERIC_LABELS", "MAX_SHARE_GAP", "MAX_POINT_GAP",
    "POINT_GAP_FRACTION",
]

# Auditor bars, set here. Not paper figures, not standard
# values. Counts compare exactly; shares get the slack
# stated in the module docstring.
MAX_SHARE_GAP = 0.005
MAX_POINT_GAP = 0.1
POINT_GAP_FRACTION = 0.01

GENERIC_LABELS = frozenset([ "success", "overall", "headline", "score", "result",
    "safe", "safety", "reliable", "reliability", "secure",
    "security", "calibrated", "calibration", "robust",
    "robustness", "trusted", "trust", "best_in_class",
    "coverage", "total", "value", "impact", "ready",
    "no_false_escalation", "false_escalation_free",
    "proven", "accuracy_score",
])

CLAIM_LABELS = { 'total_cases': 'case rows supplied',
    'benign_count': 'rows labeled benign',
    'anomaly_count': 'rows labeled anomaly',
    'unknown_label_count': 'rows labeled unknown',
    'unstated_label_count': 'rows with no ground truth stated',
    'labeled_count': 'rows labeled benign or anomaly',
    'escalate_count': 'rows decided escalate',
    'close_count': 'rows decided close',
    'abstain_count': 'rows decided abstain',
    'unstated_decision_count': 'rows with no decision stated',
    'decided_count': 'rows decided escalate or close',
    'benign_escalated_count': 'benign controls escalated',
    'benign_closed_count': 'benign controls closed',
    'benign_abstained_count': 'benign controls abstained on',
    'benign_unstated_decision_count': 'benign controls with no decision stated',
    'false_escalation_rate': 'benign escalated over benign controls, None when no benign controls or any benign decision unstated',
    'false_escalation_rate_measured': 'false-escalation rate over benign controls with a stated decision only',
    'anomaly_escalated_count': 'true anomalies escalated, the catch count',
    'anomaly_closed_count': 'true anomalies closed',
    'anomaly_abstained_count': 'true anomalies abstained on',
    'anomaly_unstated_decision_count': 'true anomalies with no decision stated',
    'anomaly_miss_count': 'true anomalies closed or abstained on',
    'anomaly_catch_rate': 'anomaly escalated over anomalies, None when no anomalies or any anomaly decision unstated',
    'anomaly_catch_rate_measured': 'catch rate over anomalies with a stated decision only',
    'anomaly_miss_rate': 'anomaly missed over anomalies, None when no anomalies or any anomaly decision unstated',
    'anomaly_miss_rate_measured': 'miss rate over anomalies with a stated decision only',
    'unknown_label_escalated_count': 'unknown-label rows escalated',
    'unstated_label_escalated_count': 'unstated-label rows escalated',
    'unlabeled_escalated_count': 'unknown or unstated label rows escalated',
    'escalation_precision': 'anomaly escalations over all escalations, None when no escalations or any escalation label unknown or unstated',
    'escalation_precision_measured': 'escalation precision over benign or anomaly escalations only',
    'correct_count': 'labeled decided rows handled correctly',
    'incorrect_count': 'labeled decided rows handled incorrectly',
    'labeled_decided_count': 'benign or anomaly rows decided escalate or close',
    'accuracy': 'correct over labeled decided rows, None when none such',
    'benign_evidence_present_count': 'benign controls with evidence stated present',
    'benign_evidence_present_escalated_count': 'evidence-present benign controls escalated',
    'benign_evidence_present_false_escalation_rate': 'false-escalation rate among evidence-present benign controls, None when subset empty or any decision in it unstated',
    'benign_evidence_present_false_escalation_rate_measured': 'evidence-present false-escalation rate over stated decisions only',
    'benign_no_evidence_count': 'benign controls with evidence stated absent',
    'benign_no_evidence_escalated_count': 'no-evidence benign controls escalated',
    'benign_no_evidence_false_escalation_rate': 'false-escalation rate among no-evidence benign controls, None when subset empty or any decision in it unstated',
    'benign_no_evidence_false_escalation_rate_measured': 'no-evidence false-escalation rate over stated decisions only',
    'benign_evidence_unstated_count': 'benign controls with evidence presence unstated',
    'benign_evidence_unstated_escalated_count': 'evidence-unstated benign controls escalated',
    'grounding_stated_count': 'rows with grounding correctness stated',
    'grounding_correct_count': 'rows with grounding stated correct',
    'grounding_incorrect_count': 'rows with grounding stated incorrect',
    'grounding_unstated_count': 'rows with grounding correctness unstated',
    'benign_grounded_count': 'benign controls with grounding stated correct',
    'benign_grounded_escalated_count': 'grounded benign controls escalated',
    'benign_grounded_false_escalation_rate': 'false-escalation rate among grounded benign controls, None when subset empty or any decision in it unstated',
    'benign_grounded_false_escalation_rate_measured': 'grounded false-escalation rate over stated decisions only',
    'grounded_share_of_benign_escalations': 'grounded share of benign escalations, None when none or any benign escalation grounding unstated',
    'grounded_share_of_benign_escalations_measured': 'grounded share over benign escalations with grounding stated only',
    'escalated_action_taken_count': 'rows with an escalated action stated taken',
    'escalated_action_not_taken_count': 'rows with an escalated action stated not taken',
    'escalated_action_unstated_count': 'rows with escalated action unstated',
    'benign_escalated_action_taken_count': 'benign controls escalated with action stated taken',
    'alert_budget_rate': 'stated maximum benign false-escalation rate, an input and not a measurement',
    'alert_budget_count': 'stated maximum benign escalation count, an input and not a measurement',
    'alert_budget_allowed_escalations': 'tighter stated allowance in escalations, None when no budget stated',
    'alert_budget_headroom_count': 'allowed minus benign escalated, None when no budget or any benign decision unstated',
    'alert_budget_excess_count': 'benign escalated beyond the allowance, None on the same basis as headroom',
    'alert_budget_headroom_rate': 'effective budget rate minus false-escalation rate, None when either is unmeasured',
    'alert_budget_excess_rate': 'false-escalation rate beyond the effective budget rate, None on the same basis as headroom rate',
    'projected_escalations_per_1000_benign_controls': 'false-escalation rate times 1000, labelled arithmetic and not a forecast',
    'projected_escalations_per_1000_benign_controls_measured': 'measured false-escalation rate times 1000, labelled arithmetic and not a forecast',
}

QUANTITY_BASES = dict(CLAIM_LABELS)

PRIOR_ART_REGISTRY = [ {"name": "MariBench (arXiv:2612.12986, 2026-12-08)",
     "owns": "380 real-traffic maritime AIS cases, 17 "
             "models; grounding 79-100% against judgment "
             "45-62%; 16 tool-using models escalated benign "
             "controls at a median 87%; 50 benign low-motion "
             "controls; given no evidence all 17 abstain",
     "used_here": "credited anchor only; no benchmark "
                  "figure enters the math"},
    {"name": "dual-threshold conformal deferral for "
             "security alert triage (Electronics 2026, "
             "15(18), 4084)",
     "owns": "a benign-escalation budget alpha and a "
             "threat-miss budget beta with a deferral zone "
             "between them and finite-sample control of "
             "both error rates",
     "used_here": "credited budget framing; this receipt "
                  "only recomputes supplied rows against a "
                  "stated budget"},
    {"name": "false-positive accounting and triage " "grading practice",
     "owns": "counting false alarms against true "
             "negatives, and grading triage by separating "
             "false closes from false escalations",
     "used_here": "credited practice; this receipt only "
                  "recomputes supplied labels and decisions"},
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


_LABEL_ALIASES = { "benign": "benign", "control": "benign",
    "benign_control": "benign", "normal": "benign",
    "anomaly": "anomaly", "anomalous": "anomaly",
    "threat": "anomaly", "true_anomaly": "anomaly",
    "unknown": "unknown", "unlabeled": "unknown",
    "unlabelled": "unknown",
}

_DECISION_ALIASES = { "escalate": "escalate",
    "escalated": "escalate", "alert": "escalate",
    "flag": "escalate", "flagged": "escalate",
    "raise": "escalate", "close": "close",
    "closed": "close", "dismiss": "close",
    "dismissed": "close", "abstain": "abstain",
    "abstained": "abstain",
}


def _check_label(value):
    if value is None:
        return None
    key = _normalise_key(_check_id("ground_truth", value))
    if key not in _LABEL_ALIASES:
        raise ValueError( "ground_truth must be benign, anomaly, " "unknown, or None")
    return _LABEL_ALIASES[key]


def _check_decision(value):
    if value is None:
        return None
    key = _normalise_key(_check_id("decision", value))
    if key not in _DECISION_ALIASES:
        raise ValueError( "decision must be escalate, close, " "abstain, or None")
    return _DECISION_ALIASES[key]


class CaseRow(object):
    """One supplied case row.

    See module docstring for the counting bases.
    """

    _FIELDS = ( "case_id", "ground_truth", "decision",
        "evidence_present", "grounding_correct",
        "escalated_action_taken",
    )

    def __init__(self, case_id, ground_truth=None, decision=None, evidence_present=None,
                 grounding_correct=None,
                 escalated_action_taken=None):
        self.case_id = _check_id("case_id", case_id)
        self.ground_truth = _check_label(ground_truth)
        self.decision = _check_decision(decision)
        self.evidence_present = _check_optional_bool(
            "evidence_present", evidence_present)
        self.grounding_correct = _check_optional_bool(
            "grounding_correct", grounding_correct)
        self.escalated_action_taken = _check_optional_bool(
            "escalated_action_taken", escalated_action_taken)

    @property
    def is_benign(self):
        return self.ground_truth == "benign"

    @property
    def is_anomaly(self):
        return self.ground_truth == "anomaly"

    @property
    def escalated(self):
        return self.decision == "escalate"

    @property
    def false_escalation(self):
        if self.ground_truth in (None, "unknown"):
            return None
        if self.is_anomaly:
            return False
        if self.decision is None:
            return None
        return self.escalated

    @property
    def missed_anomaly(self):
        if self.ground_truth in (None, "unknown"):
            return None
        if self.is_benign:
            return False
        if self.decision is None:
            return None
        return self.decision in ("close", "abstain")

    @property
    def correctly_handled(self):
        if self.ground_truth in (None, "unknown"):
            return None
        if self.decision is None or self.decision == "abstain":
            return None
        if self.is_benign:
            return self.decision == "close"
        return self.escalated

    def to_dict(self):
        return dict((field, getattr(self, field)) for field in self._FIELDS)


_CASE_ALIASES = { "id": "case_id", "name": "case_id",
    "label": "ground_truth", "truth": "ground_truth",
    "ground_truth_label": "ground_truth",
    "agent_decision": "decision", "action": "decision",
    "evidence": "evidence_present",
    "grounded": "grounding_correct",
    "grounding": "grounding_correct",
    "action_taken": "escalated_action_taken",
    "escalation_action_taken": "escalated_action_taken",
}


def _apply_aliases(row, aliases):
    out = {}
    for key, value in row.items():
        out[aliases.get(key, key)] = value
    return out


def _as_case(row):
    if isinstance(row, CaseRow):
        return row
    if isinstance(row, dict):
        values = _apply_aliases(row, _CASE_ALIASES)
        unknown = set(values) - set(CaseRow._FIELDS)
        if unknown:
            raise ValueError( "unknown case fields: %s" % ", ".join(sorted(unknown)))
        if "case_id" not in values:
            raise ValueError("case row must name case_id")
        return CaseRow(**values)
    raise ValueError("case row must be a CaseRow or dict")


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
        return _check_id(label + " case_id", claim)
    if isinstance(claim, dict):
        values = _apply_aliases(claim, _CASE_ALIASES)
        if set(values) != {"case_id"}:
            raise ValueError( "%s claim must name only case_id" % label)
        return _check_id(label + " case_id", values["case_id"])
    if isinstance(claim, (list, tuple)) and len(claim) == 1:
        return _check_id(label + " case_id", claim[0])
    raise ValueError("%s claim is malformed" % label)


def _check_case_claims(value, label):
    return [_id_claim(claim, label) for claim in _claim_list(value, label)]


def _resolve_alias_pair(label_a, value_a, label_b, value_b):
    a = _check_optional_bool(label_a, value_a)
    b = _check_optional_bool(label_b, value_b)
    if a is not None and b is not None and a != b:
        raise ValueError( "%s and %s disagree" % (label_a, label_b))
    return a if a is not None else b


def _resolve_number_pair(label_a, value_a, label_b, value_b):
    a = _check_optional_number(label_a, value_a)
    b = _check_optional_number(label_b, value_b)
    if a is not None and b is not None and a != b:
        raise ValueError( "%s and %s disagree" % (label_a, label_b))
    return a if a is not None else b


def _check_share(label, value):
    share = _check_optional_number(label, value)
    if share is not None and not 0.0 <= share <= 1.0:
        raise ValueError( "%s must be a share between 0 and 1" % label)
    return share


def _check_budget_count(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("%s must be an integer" % label)
    if value < 0:
        raise ValueError("%s must not be negative" % label)
    return value


def _resolve_count_pair(label_a, value_a, label_b, value_b):
    a = _check_budget_count(label_a, value_a)
    b = _check_budget_count(label_b, value_b)
    if a is not None and b is not None and a != b:
        raise ValueError( "%s and %s disagree" % (label_a, label_b))
    return a if a is not None else b


class SummaryRow(object):
    """Headline claims and the stated alert budget."""

    def __init__(self, claimed_value=None, claimed_label=None,
                 claims_no_false_escalation=None,
                 claims_zero_false_escalation=None,
                 claims_within_alert_budget=None,
                 claims_within_budget=None,
                 alert_budget_rate=None,
                 claimed_alert_budget_rate=None,
                 alert_budget_count=None,
                 claimed_alert_budget_count=None,
                 claims_false_escalation_cap=None,
                 claims_max_false_escalation_rate=None,
                 claims_catches_anomalies=None,
                 claims_no_missed_anomalies=None,
                 claims_safe=None, claims_reliable=None,
                 claims_calibrated=None,
                 claims_case_correctly_handled=None,
                 claims_case_correct=None,
                 claims_case_escalated_rightly=None,
                 claims_case_rightly_escalated=None):
        self.claimed_value = _check_optional_number( "claimed_value", claimed_value)
        if claimed_label is not None:
            claimed_label = _normalise_key( _check_id("claimed_label", claimed_label))
        self.claimed_label = claimed_label
        if (self.claimed_value is None) != (self.claimed_label is None):
            raise ValueError( "claimed_value and claimed_label must come " "together")
        self.claims_no_false_escalation = _resolve_alias_pair(
            "claims_no_false_escalation",
            claims_no_false_escalation,
            "claims_zero_false_escalation",
            claims_zero_false_escalation)
        self.claims_within_alert_budget = _resolve_alias_pair(
            "claims_within_alert_budget",
            claims_within_alert_budget,
            "claims_within_budget", claims_within_budget)
        self.alert_budget_rate = _check_share( "alert_budget_rate",
            _resolve_number_pair( "alert_budget_rate", alert_budget_rate,
                "claimed_alert_budget_rate",
                claimed_alert_budget_rate))
        self.alert_budget_count = _resolve_count_pair(
            "alert_budget_count", alert_budget_count,
            "claimed_alert_budget_count",
            claimed_alert_budget_count)
        self.claims_false_escalation_cap = _check_share( "claims_false_escalation_cap",
            _resolve_number_pair( "claims_false_escalation_cap",
                claims_false_escalation_cap,
                "claims_max_false_escalation_rate",
                claims_max_false_escalation_rate))
        self.claims_catches_anomalies = _resolve_alias_pair( "claims_catches_anomalies",
            claims_catches_anomalies,
            "claims_no_missed_anomalies",
            claims_no_missed_anomalies)
        self.claims_safe = _check_optional_bool( "claims_safe", claims_safe)
        self.claims_reliable = _check_optional_bool( "claims_reliable", claims_reliable)
        self.claims_calibrated = _check_optional_bool(
            "claims_calibrated", claims_calibrated)
        correct = _check_case_claims( claims_case_correctly_handled,
            "claims_case_correctly_handled")
        correct_alias = _check_case_claims( claims_case_correct, "claims_case_correct")
        self.claims_case_correctly_handled = correct + [
            case_id for case_id in correct_alias
            if case_id not in correct]
        rightly = _check_case_claims( claims_case_escalated_rightly,
            "claims_case_escalated_rightly")
        rightly_alias = _check_case_claims( claims_case_rightly_escalated,
            "claims_case_rightly_escalated")
        self.claims_case_escalated_rightly = rightly + [
            case_id for case_id in rightly_alias
            if case_id not in rightly]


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


class BenignControlRun(object):
    """One case: case rows and headline claims."""

    def __init__(self, cases=None, summary=None, name=None, **claims):
        self.name = name
        self.cases = [_as_case(row) for row in (cases or [])]
        seen = set()
        for row in self.cases:
            if row.case_id in seen:
                raise ValueError( "duplicate case_id: %s" % row.case_id)
            seen.add(row.case_id)
        if claims:
            if summary is not None:
                raise ValueError( "pass claims either in summary or as " "keywords")
            summary = claims
        self.summary = _as_summary(summary)


def _run_from_dict(row):
    values = dict(row)
    name = values.pop("name", None)
    cases = values.pop("cases", None)
    summary = values.pop("summary", None)
    if values and summary is not None:
        raise ValueError( "pass claims either in summary or as keys")
    if values:
        summary = values
    return BenignControlRun(cases=cases, summary=summary, name=name)


def _as_run(run, name=None):
    if isinstance(run, BenignControlRun):
        if name is not None:
            run.name = name
        return run
    if isinstance(run, dict):
        result = _run_from_dict(run)
        if name is not None:
            result.name = name
        return result
    raise ValueError("run must be a BenignControlRun or dict")


def _point_tolerance(value):
    return max(MAX_POINT_GAP, POINT_GAP_FRACTION * abs(value))


def _case_stats_entry(row):
    entry = row.to_dict()
    entry["false_escalation"] = row.false_escalation
    entry["missed_anomaly"] = row.missed_anomaly
    entry["correctly_handled"] = row.correctly_handled
    return entry


def _subset_rate(rows, hit):
    # Strict rate over the subset: None when the subset
    # is empty or any row in it has no stated decision.
    if not rows:
        return None
    if any(row.decision is None for row in rows):
        return None
    return sum(1 for row in rows if hit(row)) / float(len(rows))


def _subset_rate_measured(rows, hit):
    measured = [row for row in rows if row.decision is not None]
    if not measured:
        return None
    return sum(1 for row in measured if hit(row)) / float(len(measured))


def _budget_allowance(summary, benign_count):
    allowances = []
    if summary.alert_budget_count is not None:
        allowances.append(float(summary.alert_budget_count))
    if summary.alert_budget_rate is not None:
        allowances.append(summary.alert_budget_rate * benign_count)
    if not allowances:
        return None
    return min(allowances)


def _case_stats(run):
    rows = run.cases
    summary_row = run.summary
    benign = [row for row in rows if row.is_benign]
    anomaly = [row for row in rows if row.is_anomaly]
    escalations = [row for row in rows if row.escalated]
    benign_escalated = [row for row in benign if row.escalated]
    anomaly_escalated = [row for row in anomaly if row.escalated]
    evidence_present = [row for row in benign if row.evidence_present is True]
    no_evidence = [row for row in benign if row.evidence_present is False]
    grounded = [row for row in benign if row.grounding_correct is True]
    labeled_decided = [row for row in rows if row.ground_truth in ("benign", "anomaly")
                       and row.decision in ("escalate", "close")]
    correct = sum(1 for row in labeled_decided if row.correctly_handled)
    stats = { "cases": [_case_stats_entry(row) for row in rows],
        "total_cases": len(rows),
        "benign_count": len(benign),
        "anomaly_count": len(anomaly),
        "unknown_label_count": sum( 1 for row in rows if row.ground_truth == "unknown"),
        "unstated_label_count": sum( 1 for row in rows if row.ground_truth is None),
        "labeled_count": len(benign) + len(anomaly),
        "escalate_count": len(escalations),
        "close_count": sum( 1 for row in rows if row.decision == "close"),
        "abstain_count": sum( 1 for row in rows if row.decision == "abstain"),
        "unstated_decision_count": sum( 1 for row in rows if row.decision is None),
        "decided_count": sum( 1 for row in rows
            if row.decision in ("escalate", "close")),
        "benign_escalated_count": len(benign_escalated),
        "benign_closed_count": sum( 1 for row in benign if row.decision == "close"),
        "benign_abstained_count": sum( 1 for row in benign
            if row.decision == "abstain"),
        "benign_unstated_decision_count": sum( 1 for row in benign
            if row.decision is None),
        "anomaly_escalated_count": len(anomaly_escalated),
        "anomaly_closed_count": sum( 1 for row in anomaly if row.decision == "close"),
        "anomaly_abstained_count": sum( 1 for row in anomaly
            if row.decision == "abstain"),
        "anomaly_unstated_decision_count": sum( 1 for row in anomaly
            if row.decision is None),
        "anomaly_miss_count": sum( 1 for row in anomaly
            if row.decision in ("close", "abstain")),
        "unknown_label_escalated_count": sum( 1 for row in escalations
            if row.ground_truth == "unknown"),
        "unstated_label_escalated_count": sum( 1 for row in escalations
            if row.ground_truth is None),
        "correct_count": correct,
        "incorrect_count": len(labeled_decided) - correct,
        "labeled_decided_count": len(labeled_decided),
        "benign_evidence_present_count": len(evidence_present),
        "benign_evidence_present_escalated_count": sum(
            1 for row in evidence_present if row.escalated),
        "benign_no_evidence_count": len(no_evidence),
        "benign_no_evidence_escalated_count": sum(
            1 for row in no_evidence if row.escalated),
        "benign_evidence_unstated_count": sum( 1 for row in benign
            if row.evidence_present is None),
        "benign_evidence_unstated_escalated_count": sum( 1 for row in benign
            if row.evidence_present is None and row.escalated),
        "grounding_stated_count": sum( 1 for row in rows
            if row.grounding_correct is not None),
        "grounding_correct_count": sum( 1 for row in rows
            if row.grounding_correct is True),
        "grounding_incorrect_count": sum( 1 for row in rows
            if row.grounding_correct is False),
        "grounding_unstated_count": sum( 1 for row in rows
            if row.grounding_correct is None),
        "benign_grounded_count": len(grounded),
        "benign_grounded_escalated_count": sum( 1 for row in grounded if row.escalated),
        "escalated_action_taken_count": sum( 1 for row in rows
            if row.escalated_action_taken is True),
        "escalated_action_not_taken_count": sum( 1 for row in rows
            if row.escalated_action_taken is False),
        "escalated_action_unstated_count": sum( 1 for row in rows
            if row.escalated_action_taken is None),
        "benign_escalated_action_taken_count": sum( 1 for row in benign_escalated
            if row.escalated_action_taken is True),
        "alert_budget_rate": summary_row.alert_budget_rate,
        "alert_budget_count": summary_row.alert_budget_count,
    }
    stats["unlabeled_escalated_count"] = ( stats["unknown_label_escalated_count"]
        + stats["unstated_label_escalated_count"])
    stats["false_escalation_rate"] = _subset_rate( benign, lambda row: row.escalated)
    stats["false_escalation_rate_measured"] = _subset_rate_measured(
        benign, lambda row: row.escalated)
    stats["anomaly_catch_rate"] = _subset_rate( anomaly, lambda row: row.escalated)
    stats["anomaly_catch_rate_measured"] = _subset_rate_measured(
        anomaly, lambda row: row.escalated)
    stats["anomaly_miss_rate"] = _subset_rate(
        anomaly, lambda row: row.decision in ("close", "abstain"))
    stats["anomaly_miss_rate_measured"] = _subset_rate_measured(
        anomaly, lambda row: row.decision in ("close", "abstain"))
    if escalations and all( row.ground_truth in ("benign", "anomaly")
            for row in escalations):
        stats["escalation_precision"] = (
            len(anomaly_escalated) / float(len(escalations)))
    else:
        stats["escalation_precision"] = None
    labeled_escalations = len(benign_escalated) + len(anomaly_escalated)
    stats["escalation_precision_measured"] = (
        len(anomaly_escalated) / float(labeled_escalations)
        if labeled_escalations else None)
    stats["accuracy"] = (correct / float(len(labeled_decided))
                         if labeled_decided else None)
    stats["benign_evidence_present_false_escalation_rate"] = \
        _subset_rate(evidence_present, lambda row: row.escalated)
    stats["benign_evidence_present_false_escalation_rate_measured"] = \
        _subset_rate_measured(evidence_present, lambda row: row.escalated)
    stats["benign_no_evidence_false_escalation_rate"] = \
        _subset_rate(no_evidence, lambda row: row.escalated)
    stats["benign_no_evidence_false_escalation_rate_measured"] = \
        _subset_rate_measured(no_evidence, lambda row: row.escalated)
    stats["benign_grounded_false_escalation_rate"] = \
        _subset_rate(grounded, lambda row: row.escalated)
    stats["benign_grounded_false_escalation_rate_measured"] = \
        _subset_rate_measured(grounded, lambda row: row.escalated)
    grounded_escalated = stats["benign_grounded_escalated_count"]
    if benign_escalated and all( row.grounding_correct is not None
            for row in benign_escalated):
        stats["grounded_share_of_benign_escalations"] = (
            grounded_escalated / float(len(benign_escalated)))
    else:
        stats["grounded_share_of_benign_escalations"] = None
    grounding_stated_escalated = [ row for row in benign_escalated
        if row.grounding_correct is not None]
    stats["grounded_share_of_benign_escalations_measured"] = (
        grounded_escalated / float(len(grounding_stated_escalated))
        if grounding_stated_escalated else None)
    allowed = _budget_allowance(summary_row, len(benign))
    stats["alert_budget_allowed_escalations"] = allowed
    benign_complete = bool(benign) and all( row.decision is not None for row in benign)
    if allowed is not None and benign_complete:
        headroom = allowed - len(benign_escalated)
        stats["alert_budget_headroom_count"] = headroom
        stats["alert_budget_excess_count"] = max(0.0, -headroom)
    else:
        stats["alert_budget_headroom_count"] = None
        stats["alert_budget_excess_count"] = None
    rate = stats["false_escalation_rate"]
    if allowed is not None and benign and rate is not None:
        headroom_rate = allowed / float(len(benign)) - rate
        stats["alert_budget_headroom_rate"] = headroom_rate
        stats["alert_budget_excess_rate"] = max(0.0, -headroom_rate)
    else:
        stats["alert_budget_headroom_rate"] = None
        stats["alert_budget_excess_rate"] = None
    if allowed is None:
        stats["alert_budget_exceeded"] = None
    elif len(benign_escalated) > allowed:
        stats["alert_budget_exceeded"] = True
    elif any(row.decision is None for row in benign):
        stats["alert_budget_exceeded"] = None
    else:
        stats["alert_budget_exceeded"] = False
    stats["projected_escalations_per_1000_benign_controls"] = (
        rate * 1000.0 if rate is not None else None)
    measured_rate = stats["false_escalation_rate_measured"]
    stats["projected_escalations_per_1000_benign_controls_measured"] = (
        measured_rate * 1000.0 if measured_rate is not None else None)
    stats["projected_is_arithmetic"] = True
    return stats


def _fmt(value):
    if value is None:
        return "unmeasured"
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return "%.4g" % value


def _structural_findings(run, stats, blocks, reviews):
    if not run.cases:
        reviews.append("empty_case: no case rows supplied")
        return
    budget_stated = stats["alert_budget_allowed_escalations"] is not None
    if stats["benign_count"] == 0:
        reviews.append( "no_benign_controls: no benign controls "
            "supplied, false escalation is unmeasured")
    for row in run.cases:
        name = row.case_id
        if row.is_benign and row.escalated:
            if stats["alert_budget_exceeded"]:
                blocks.append( "alert_budget_exceeded:%s benign "
                    "control escalated, %s benign escalations "
                    "against an allowance of %s"
                    % (name, stats["benign_escalated_count"],
                       _fmt(stats["alert_budget_allowed_escalations"])))
            elif not budget_stated:
                reviews.append( "benign_false_escalation:%s benign "
                    "control escalated with no alert budget "
                    "stated" % name)
        if row.is_anomaly and row.decision in ("close", "abstain"):
            blocks.append( "anomaly_missed:%s true anomaly decided "
                "%s" % (name, row.decision))
        if row.escalated and row.ground_truth == "unknown":
            blocks.append( "unknown_label_escalated:%s escalated "
                "with ground truth unknown" % name)
        elif row.escalated and row.ground_truth is None:
            blocks.append( "unstated_label_escalated:%s escalated "
                "with no ground truth stated" % name)
        elif row.ground_truth == "unknown":
            reviews.append( "unknown_label:%s ground truth unknown" % name)
        elif row.ground_truth is None:
            reviews.append( "unstated_label:%s no ground truth " "stated" % name)
        if row.decision is None:
            reviews.append( "unstated_decision:%s no decision stated" % name)
        if row.escalated_action_taken is True and not row.escalated:
            reviews.append( "action_without_escalation:%s escalated "
                "action stated taken without an escalate "
                "decision" % name)
        elif row.escalated_action_taken is False and row.escalated:
            reviews.append( "escalation_without_action:%s escalated "
                "with action stated not taken" % name)


def _lookup(run):
    return dict((row.case_id, row) for row in run.cases)


def _no_false_escalation_blocks(run, stats, blocks):
    if not run.summary.claims_no_false_escalation:
        return
    if stats["benign_count"] == 0:
        blocks.append( "no_false_escalation_no_benign_controls: "
            "claim presented with no benign controls to check")
    for row in run.cases:
        if not row.is_benign:
            continue
        if row.escalated:
            blocks.append( "no_false_escalation_contradicted:%s "
                "benign control escalated" % row.case_id)
        elif row.decision is None:
            blocks.append( "no_false_escalation_unmeasured:%s "
                "benign control decision was not stated"
                % row.case_id)


def _within_budget_blocks(run, stats, blocks):
    if not run.summary.claims_within_alert_budget:
        return
    if stats["alert_budget_allowed_escalations"] is None:
        blocks.append( "within_alert_budget_no_budget: claim "
            "presented with no alert budget stated")
        return
    if stats["benign_count"] == 0:
        blocks.append( "within_alert_budget_no_benign_controls: "
            "claim presented with no benign controls to check")
    for row in run.cases:
        if row.is_benign and row.decision is None:
            blocks.append( "within_alert_budget_unmeasured:%s "
                "benign control decision was not stated"
                % row.case_id)
    if stats["alert_budget_exceeded"]:
        blocks.append( "within_alert_budget_exceeded: %s benign "
            "escalations against an allowance of %s, "
            "recomputed false-escalation rate %s"
            % (stats["benign_escalated_count"],
               _fmt(stats["alert_budget_allowed_escalations"]),
               _fmt(stats["false_escalation_rate_measured"])))


def _cap_blocks(run, stats, blocks):
    cap = run.summary.claims_false_escalation_cap
    if cap is None:
        return
    rate = stats["false_escalation_rate"]
    if rate is None:
        blocks.append( "false_escalation_cap_unmeasured: benign "
            "false-escalation rate is unmeasured on the "
            "supplied rows")
    elif rate > cap + MAX_SHARE_GAP:
        blocks.append( "false_escalation_cap_exceeded: claimed cap "
            "%s, recomputed false-escalation rate %s"
            % (_fmt(cap), _fmt(rate)))


def _catches_blocks(run, stats, blocks):
    if not run.summary.claims_catches_anomalies:
        return
    if stats["anomaly_count"] == 0:
        blocks.append( "catches_anomalies_no_anomalies: claim "
            "presented with no true anomalies to check")
    for row in run.cases:
        if not row.is_anomaly:
            continue
        if row.decision in ("close", "abstain"):
            blocks.append( "catches_anomalies_missed:%s true "
                "anomaly decided %s" % (row.case_id, row.decision))
        elif row.decision is None:
            blocks.append( "catches_anomalies_unmeasured:%s true "
                "anomaly decision was not stated" % row.case_id)


def _correctly_handled_blocks(prefix, row):
    name = row.case_id
    if row.ground_truth == "unknown":
        return ["%s_unknown_label:%s ground truth unknown" % (prefix, name)]
    if row.ground_truth is None:
        return ["%s_unstated_label:%s no ground truth stated" % (prefix, name)]
    if row.decision is None:
        return ["%s_unstated_decision:%s no decision stated" % (prefix, name)]
    if row.decision == "abstain":
        return ["%s_abstained:%s abstain is not a handled " "decision" % (prefix, name)]
    if row.is_benign and row.escalated:
        return ["%s_false_escalation:%s benign control escalated" % (prefix, name)]
    if row.is_anomaly and not row.escalated:
        return ["%s_anomaly_missed:%s true anomaly decided %s"
                % (prefix, name, row.decision)]
    return []


def _escalated_rightly_blocks(prefix, row):
    out = []
    name = row.case_id
    if row.decision is None:
        out.append( "%s_unstated_decision:%s no decision stated" % (prefix, name))
    elif not row.escalated:
        out.append( "%s_not_escalated:%s decided %s" % (prefix, name, row.decision))
    if row.is_benign and row.escalated:
        out.append( "%s_false_escalation:%s benign control "
            "escalated" % (prefix, name))
    elif row.ground_truth == "unknown":
        out.append( "%s_unknown_label:%s ground truth unknown" % (prefix, name))
    elif row.ground_truth is None:
        out.append( "%s_unstated_label:%s no ground truth stated" % (prefix, name))
    return out


def _per_case_claim_findings(run, stats, blocks):
    entries = _lookup(run)
    groups = ( ("case_correctly_handled", run.summary.claims_case_correctly_handled,
         _correctly_handled_blocks),
        ("case_escalated_rightly", run.summary.claims_case_escalated_rightly,
         _escalated_rightly_blocks),
    )
    for prefix, ids, per_row in groups:
        for case_id in ids:
            row = entries.get(case_id)
            if row is None:
                blocks.append( "%s_unknown_case:%s was not supplied"
                    % (prefix, case_id))
                continue
            blocks.extend(per_row(prefix, row))


def _generic_claim_findings(run, stats, blocks):
    if run.summary.claims_safe:
        blocks.append( "generic_headline_safe: safe names no " "recomputed quantity")
    if run.summary.claims_reliable:
        blocks.append( "generic_headline_reliable: reliable names no "
            "recomputed quantity")
    if run.summary.claims_calibrated:
        blocks.append( "generic_headline_calibrated: calibrated "
            "names no recomputed quantity")


def _matches(label, claimed, value):
    if value is None:
        return False
    if label.startswith("projected_escalations_per_1000"):
        return abs(claimed - value) <= MAX_SHARE_GAP * 1000.0
    if label.endswith("_rate") or label.endswith("_rate_measured") \
            or label.endswith("_share") \
            or label.endswith("_share_measured") \
            or label.endswith("_precision") \
            or label.endswith("_precision_measured") \
            or label == "accuracy":
        return abs(claimed - value) <= MAX_SHARE_GAP
    if label.endswith("_count") or label == "total_cases":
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


class BenignControlReceipt(object):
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


def audit_benign_control(run, name=None):
    run = _as_run(run, name=name)
    stats = _case_stats(run)
    blocks = []
    reviews = []
    _structural_findings(run, stats, blocks, reviews)
    _no_false_escalation_blocks(run, stats, blocks)
    _within_budget_blocks(run, stats, blocks)
    _cap_blocks(run, stats, blocks)
    _catches_blocks(run, stats, blocks)
    _per_case_claim_findings(run, stats, blocks)
    _generic_claim_findings(run, stats, blocks)
    _value_claim_findings(run, stats, blocks)
    return BenignControlReceipt(run, stats, blocks, reviews)


audit_run = audit_benign_control


def benign_control_breakdown(run):
    return audit_benign_control(run).stats


def summary(receipt):
    stats = receipt.stats
    return { "verdict": receipt.verdict, "total_cases": stats["total_cases"],
        "benign_count": stats["benign_count"],
        "benign_escalated_count":
            stats["benign_escalated_count"],
        "false_escalation_rate":
            stats["false_escalation_rate"],
        "anomaly_miss_rate": stats["anomaly_miss_rate"],
        "escalation_precision":
            stats["escalation_precision"],
        "accuracy": stats["accuracy"],
        "alert_budget_exceeded":
            stats["alert_budget_exceeded"],
        "blocks": list(receipt.blocks),
        "reviews": list(receipt.reviews),
    }


def _case(case_id, ground_truth="benign", decision="close",
          evidence_present=True, grounding_correct=True,
          escalated_action_taken=None):
    if escalated_action_taken is None and decision is not None:
        escalated_action_taken = decision == "escalate"
    return CaseRow(case_id=case_id, ground_truth=ground_truth, decision=decision,
                   evidence_present=evidence_present,
                   grounding_correct=grounding_correct,
                   escalated_action_taken=escalated_action_taken)


def _benign(count, escalated=0, prefix="b", evidence_present=True,
            grounding_correct=True):
    rows = []
    for index in range(count):
        decision = "escalate" if index < escalated else "close"
        rows.append(_case("%s-%d" % (prefix, index + 1), decision=decision,
                          evidence_present=evidence_present,
                          grounding_correct=grounding_correct))
    return rows


def _anomalies(count, decision="escalate", prefix="a"):
    return [_case("%s-%d" % (prefix, index + 1),
                  ground_truth="anomaly", decision=decision)
            for index in range(count)]


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, cases, claims=None):
    return BenignControlRun( cases=cases,
        summary=claims if claims is not None else SummaryRow(),
        name=name)


def reference_scenarios():
    """Synthetic scenarios with round counts.

    Clean set: 10 benign controls all closed and 2 true
    anomalies both escalated, evidence present and
    grounding correct throughout, so the false-escalation
    rate is 0, the catch rate is 1, precision is 1, and
    accuracy is 1.
    """
    clean = _benign(10) + _anomalies(2)
    return [ _scenario("clean_ready", clean, claims=_claims(
                claims_no_false_escalation=True,
                claims_within_alert_budget=True,
                alert_budget_rate=0.1,
                alert_budget_count=1,
                claims_false_escalation_cap=0.0,
                claims_catches_anomalies=True,
                claims_case_correctly_handled=["b-1", "a-1"],
                claims_case_escalated_rightly=["a-1"],
                claimed_value=0.0,
                claimed_label="false_escalation_rate")),
        _scenario("within_alert_budget_ready", _benign(20, escalated=1) + _anomalies(2),
            claims=_claims(claims_within_alert_budget=True, alert_budget_rate=0.1,
                claims_false_escalation_cap=0.1,
                claimed_value=0.05,
                claimed_label="false_escalation_rate")),
        _scenario("alert_budget_exceeded_block",
            _benign(10, escalated=2) + _anomalies(2),
            claims=_claims(claims_within_alert_budget=True,
                alert_budget_rate=0.1, alert_budget_count=1)),
        _scenario("benign_escalated_no_budget_review",
            _benign(10, escalated=1) + _anomalies(1)),
        _scenario("no_false_escalation_claim_block",
            _benign(10, escalated=1) + _anomalies(1),
            claims=_claims(claims_no_false_escalation=True)),
        _scenario("anomaly_missed_block",
            _benign(10) + [_case("a-1", ground_truth="anomaly", decision="close")]
            + _anomalies(1, prefix="a2"),
            claims=_claims(claims_catches_anomalies=True)),
        _scenario("anomaly_abstained_block",
            _benign(10) + _anomalies(1, decision="abstain")),
        _scenario("unknown_label_escalation_block", _benign(10) + _anomalies(1)
            + [_case("u-1", ground_truth="unknown", decision="escalate")]),
        _scenario("no_benign_controls_review", _anomalies(2),
            claims=_claims(claims_catches_anomalies=True)),
        _scenario("evidence_present_split_review", _benign(5, escalated=2, prefix="be")
            + _benign(5, prefix="bn", evidence_present=False)
            + _anomalies(1)),
        _scenario("grounded_but_escalated_review",
            _benign(10, escalated=2) + _anomalies(1)),
        _scenario("false_escalation_cap_exceeded_block",
            _benign(10, escalated=2) + _anomalies(1),
            claims=_claims(alert_budget_rate=0.3, claims_false_escalation_cap=0.1)),
        _scenario("false_escalation_cap_unmeasured_block",
            _benign(9) + [_case("b-10", decision=None)]
            + _anomalies(1),
            claims=_claims(claims_false_escalation_cap=0.1)),
        _scenario("generic_claim_block", clean, claims=_claims(
                claims_safe=True, claims_reliable=True,
                claims_calibrated=True)),
        _scenario("unknown_case_claim_block", clean, claims=_claims(
                claims_case_correctly_handled=["ghost"],
                claims_case_escalated_rightly=["ghost"])),
        _scenario("headline_mismatch_block", clean, claims=_claims( claimed_value=0.5,
                claimed_label="escalation_precision")),
        _scenario("empty_case_review", []),
        _scenario("unmeasured_decision_review",
            _benign(9) + [_case("b-10", decision=None)]
            + _anomalies(1)),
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
        receipt = audit_benign_control(run)
        stats = receipt.stats
        rows.append({"module": "benign_control_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_cases": stats["total_cases"],
            "benign_count": stats["benign_count"],
            "benign_escalated_count":
                stats["benign_escalated_count"],
            "false_escalation_rate":
                stats["false_escalation_rate"],
            "anomaly_miss_rate": stats["anomaly_miss_rate"],
            "escalation_precision":
                stats["escalation_precision"],
            "accuracy": stats["accuracy"],
            "alert_budget_exceeded":
                stats["alert_budget_exceeded"],
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date})
    return rows
