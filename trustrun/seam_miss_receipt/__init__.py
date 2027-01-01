"""Seam miss receipt.

Prior art, credited, not claimed.
SpecBench (Xiao et al., arXiv:2612.13254,
Dec 8, 2026) owns the measurement: 150
repo-from-spec tasks, 1,962 capabilities,
16,597 hidden tests through the declared
public interface alone, best model 73.2%
functional completion rate (FCR) but only
8.7% of problems resolved, misses of one or
two behaviors at the hand-offs between
components, and agents stopping once their
own unit tests pass because those tests were
written from the same reading of the spec as
the implementation. None of that benchmark,
its tasks, or its numbers is claimed here,
and no SpecBench number enters the math.
SeamSpec owns locked, human-approved rules
backed by tests, enforced at stop, commit,
and CI. agent-guard owns refusing coding
agent shortcuts and gating completion claims
on matching checks. TestMu AI's SEAMS
framework owns multi-agent handoff contract
testing. A seam-audit skill owns design-time
seam assumption tables. None of those tools
or their checks is claimed here.

The unclaimed slice built here is the open,
deterministic, independent spec-derived
seam-probe false-stop receipt over supplied
rows only. One case supplies the capability
rows of one repo-from-spec delivery (id,
the components it spans, the agent's own
self-test result, an independent probe
result derived from the spec rather than
from the agent's reading, and optional
behavior counts), the seam rows (id, the
two components handed off between, whether
the agent's self-tests cover that hand-off,
and an independent seam probe result), and
any headline claims. The receipt recomputes
the capability pass share, how many
capabilities were never independently
probed, where probe failures concentrate
(cross-component versus single-component),
how many capabilities the agent's green
self-tests waved through that the
independent probe failed (the false stop),
how many failing capabilities missed only
one or two behaviors, which seams no
self-test covers, and whether the headline
claims survive those numbers.

Counting bases, stated once. The named
denominator for the functional completion
share (fcr_share) is all supplied
capabilities: an unprobed capability is not
a pass, so it sits in the denominator and
not the numerator. The probed pass share
uses independently probed capabilities
only. A probe row marked not independent
(probe_independent False) is excluded from
every probe count and named separately,
because a probe derived from the agent's
own reading cannot certify the false stop
either way; it is never counted as a pass
and never as a failure. The false-stop
share denominator is capabilities that are
both self-test green and independently
probed. A capability spans a seam when it
names two or more components. Duplicate
capability ids and duplicate seam ids are
rejected, because per-row accounting needs
unique rows. A seam naming a capability id
that was not supplied is rejected.

Headline checks block by name: a repo
complete or all capabilities pass claim
signed while any capability failed the
independent probe, was never probed, or no
capability was supplied at all; a self-tests
sufficient claim signed while any false
stop exists; and a claimed rate that
differs from the recomputed share its label
promises by more than half a percentage
point, or that promises a share the rows do
not measure. Generic headline labels
(success, overall, headline) promise the
functional completion share, and a generic
headline signed over an incomplete delivery
blocks even when the number matches the
recomputed share. Probe failures, false
stops, unprobed capabilities, uncovered or
failed seams, cross-component failure
concentration, non-independent probes,
cross-component capabilities with no seam
rows supplied, an empty capability list,
and a missing headline review by name.
Undefined quantities are None, never zero
and never guessed: every share on a zero
denominator, the false-stop share with no
self-green probed capability, and the
near-miss count when no failing capability
carries behavior counts.

Scope: a deterministic auditor over supplied
rows. It judges the accounting and the
headline, not whether the spec was right,
whether a probe was well written, or
whether the code is good. The claim-matching
tolerance is an auditor bar set here, not a
finding from the credited work. The
reference scenarios are deterministic
synthetic stub cases with round numbers,
labelled synthetic. They are not
measurements of any model, agent, benchmark,
or repository.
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
# A failing capability that missed at most
# this many supplied behaviors is a near
# miss, the one-or-two-behavior shape the
# credited benchmark reports.
NEAR_MISS_MAX_MISSED = 2

# Claimed headline labels the receipt can
# check, normalised, mapped to the quantity
# each label promises. Generic success labels
# promise the functional completion share, so
# a generic headline over an incomplete
# delivery blocks.
CLAIM_LABELS = {
    "fcr": "fcr_share",
    "fcr_share": "fcr_share",
    "functional_completion_rate": "fcr_share",
    "capability_pass_share": "fcr_share",
    "capabilities_pass_share": "fcr_share",
    "probed_pass_share": "probed_pass_share",
    "self_test_green_share": "self_test_green_share",
    "self_test_pass_share": "self_test_green_share",
    "seam_coverage_share": "seam_self_test_coverage_share",
    "seam_self_test_coverage_share":
        "seam_self_test_coverage_share",
    "seam_probe_pass_share": "seam_probe_pass_share",
    "false_stop_share":
        "false_stop_share_of_self_green_probed",
    "cross_component_share": "cross_component_share",
    "success": "fcr_share",
    "overall": "fcr_share",
    "headline": "fcr_share",}
_GENERIC_LABELS = ("success", "overall", "headline")

# Denominators, stated once so every rate in
# the receipt can be re-checked by hand.
RATE_DENOMINATORS = {
    "fcr_share":
        "capabilities passing the independent probe / "
        "all supplied capabilities; unprobed and "
        "non-independent-probe capabilities are not "
        "passes; None when no capability was supplied",
    "probed_pass_share":
        "capabilities passing the independent probe / "
        "independently probed capabilities; None when "
        "none was independently probed",
    "probe_coverage_share":
        "independently probed capabilities / all "
        "supplied capabilities; None when no "
        "capability was supplied",
    "self_test_green_share":
        "self-test green capabilities / capabilities "
        "with a supplied self-test result; None when "
        "no self-test result was supplied",
    "false_stop_share_of_self_green_probed":
        "self-test green capabilities the independent "
        "probe failed / self-test green independently "
        "probed capabilities; None when that "
        "denominator is zero",
    "cross_component_share":
        "capabilities spanning two or more components "
        "/ all supplied capabilities; None when no "
        "capability was supplied",
    "cross_component_probe_fail_share":
        "cross-component capabilities failing the "
        "independent probe / independently probed "
        "cross-component capabilities; None when none "
        "was independently probed",
    "single_component_probe_fail_share":
        "single-component capabilities failing the "
        "independent probe / independently probed "
        "single-component capabilities; None when "
        "none was independently probed",
    "seam_miss_concentration_share":
        "cross-component probe failures / all probe "
        "failures; None when no probe failure was "
        "supplied",
    "seam_self_test_coverage_share":
        "seams the agent self-tests cover / seams "
        "with a supplied coverage answer; None when "
        "no seam carries a coverage answer",
    "seam_probe_pass_share":
        "seams passing the independent probe / "
        "independently probed seams; None when no "
        "seam was independently probed",}

PRIOR_ART_REGISTRY = (
    {"name": "SpecBench",
        "source": "Xiao et al., arXiv:2612.13254",
        "date": "2026-12-08",
        "owns": ("repo-from-spec benchmark: 150 tasks, "
            "1,962 capabilities, 16,597 public-interface "
            "tests, best 73.2% FCR and 8.7% problems, "
            "hand-off misses, self-test false stops"),
        "not_claimed": ("the benchmark, its tasks, and "
            "every number in it; no SpecBench figure "
            "enters this receipt's math"),},
    {"name": "SeamSpec",
        "source": "seamspec (PyPI)",
        "date": None,
        "owns": ("locked human-approved rules backed by "
            "tests, enforced at stop, commit, and CI"),
        "not_claimed": ("locked rules and their "
            "enforcement; no figure from it enters "
            "this receipt"),},
    {"name": "agent-guard",
        "source": "ravenrepo-agent-guard (PyPI)",
        "date": None,
        "owns": ("refusing coding agent shortcuts and "
            "gating completion claims on matching "
            "checks"),
        "not_claimed": ("shortcut refusal and claim "
            "gating in the agent loop; no figure from "
            "it enters this receipt"),},
    {"name": "TestMu AI SEAMS framework",
        "source": "TestMu AI",
        "date": "2026-11-26",
        "owns": ("multi-agent handoff contract testing "
            "with deterministic seam checks and "
            "evidence records"),
        "not_claimed": ("multi-agent handoff testing; "
            "this receipt audits one delivery's "
            "capability and seam rows, and no figure "
            "from it enters the math"),},
    {"name": "seam-audit skill",
        "source": "dqunbp/seam-audit",
        "date": None,
        "owns": ("design-time seam assumption tables "
            "with evidence and enforcement columns"),
        "not_claimed": ("the design-time audit skill; "
            "no figure from it enters this receipt"),},)

_PASS_WORDS = ("pass", "passed", "passing", "green",
    "true", "ok")
_FAIL_WORDS = ("fail", "failed", "failing", "red",
    "false")
_UNKNOWN_WORDS = ("unknown", "not_run", "not_probed",
    "unprobed", "none", "")
_COVERED_WORDS = ("covered", "true", "yes")
_UNCOVERED_WORDS = ("uncovered", "false", "no")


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


def _check_result(label, value):
    """Normalise a pass/fail/unknown result.

    Returns "pass", "fail", or None when the
    result was not supplied. Unknown is never
    read as a pass.
    """
    if value is None or isinstance(value, bool):
        if value is None:
            return None
        return "pass" if value else "fail"
    if isinstance(value, str):
        word = _normalise_key(value)
        if word in _PASS_WORDS:
            return "pass"
        if word in _FAIL_WORDS:
            return "fail"
        if word in _UNKNOWN_WORDS:
            return None
    raise ValueError(
        "%s must be 'pass', 'fail', or None, got %r"
        % (label, value))


def _check_coverage(value):
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        word = _normalise_key(value)
        if word in _COVERED_WORDS:
            return True
        if word in _UNCOVERED_WORDS:
            return False
        if word in _UNKNOWN_WORDS:
            return None
    raise ValueError(
        "self_test_covers must be True, False, or None, "
        "got %r" % (value,))


def _check_count(label, value):
    value = _check_number(label, value)
    if value < 0 or value != int(value):
        raise ValueError(
            "%s must be a non-negative whole number" % label)
    return int(value)


def _check_optional_count(label, value):
    if value is None:
        return None
    return _check_count(label, value)


def _check_components(label, value, exact=None):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)) or not value:
        raise ValueError(
            "%s must be a non-empty list of component "
            "names" % label)
    components = []
    for name in value:
        name = _check_id(label + " entry", name)
        if name not in components:
            components.append(name)
    if exact is not None and len(components) != exact:
        raise ValueError(
            "%s must name exactly %d distinct components, "
            "got %d" % (label, exact, len(components)))
    return components


@dataclass
class CapabilityRow(object):
    """One supplied capability row.

    components names every component the
    capability spans; two or more means it
    crosses a seam. self_test_result is the
    agent's own test result for the capability
    ("pass", "fail", or None when not
    supplied). probe_result is the independent
    spec-derived probe result in the same
    words; probe_independent False marks a
    probe derived from the agent's own reading,
    which the receipt excludes from every probe
    count. behaviors_total and behaviors_passed
    are optional supplied behavior counts; a
    failing capability carrying both can be
    counted as a near miss.
    """

    capability_id: object
    components: object
    self_test_result: object = None
    probe_result: object = None
    probe_independent: object = True
    behaviors_total: object = None
    behaviors_passed: object = None

    def __post_init__(self):
        self.capability_id = _check_id(
            "capability_id", self.capability_id)
        self.components = _check_components(
            "components", self.components)
        self.self_test_result = _check_result(
            "self_test_result", self.self_test_result)
        self.probe_result = _check_result(
            "probe_result", self.probe_result)
        self.probe_independent = _check_bool(
            "probe_independent", self.probe_independent)
        self.behaviors_total = _check_optional_count(
            "behaviors_total", self.behaviors_total)
        self.behaviors_passed = _check_optional_count(
            "behaviors_passed", self.behaviors_passed)
        if (self.behaviors_total is not None
                and self.behaviors_passed is not None
                and self.behaviors_passed
                > self.behaviors_total):
            raise ValueError(
                "behaviors_passed must not exceed "
                "behaviors_total")

    @property
    def cross_component(self):
        return len(self.components) >= 2

    @property
    def independently_probed(self):
        return (self.probe_result is not None
            and self.probe_independent)


@dataclass
class SeamRow(object):
    """One supplied seam row.

    components names exactly the two
    components handed off between.
    capability_ids optionally names the
    supplied capabilities that cross this
    seam. self_test_covers is True when the
    agent's own tests exercise the hand-off,
    False when they do not, and None when not
    supplied; unknown coverage is never read
    as covered. probe_result and
    probe_independent follow CapabilityRow.
    """

    seam_id: object
    components: object
    capability_ids: object = None
    self_test_covers: object = None
    probe_result: object = None
    probe_independent: object = True

    def __post_init__(self):
        self.seam_id = _check_id("seam_id", self.seam_id)
        self.components = _check_components(
            "components", self.components, exact=2)
        if self.capability_ids is None:
            self.capability_ids = []
        else:
            if isinstance(self.capability_ids, str):
                self.capability_ids = [self.capability_ids]
            if not isinstance(self.capability_ids,
                    (list, tuple)):
                raise ValueError(
                    "capability_ids must be a list of ids")
            ids = []
            for value in self.capability_ids:
                value = _check_id("capability_ids entry", value)
                if value not in ids:
                    ids.append(value)
            self.capability_ids = ids
        self.self_test_covers = _check_coverage(
            self.self_test_covers)
        self.probe_result = _check_result(
            "probe_result", self.probe_result)
        self.probe_independent = _check_bool(
            "probe_independent", self.probe_independent)

    @property
    def independently_probed(self):
        return (self.probe_result is not None
            and self.probe_independent)


# Short aliases accepted in supplied dicts,
# renamed to the canonical field. Supplying
# both an alias and its canonical field is
# an error, never a silent pick.
_CAPABILITY_ALIASES = {
    "id": "capability_id",
    "self_test": "self_test_result",
    "probe": "probe_result",
    "independent": "probe_independent",
    "total_behaviors": "behaviors_total",
    "passed_behaviors": "behaviors_passed",}
_SEAM_ALIASES = {
    "id": "seam_id",
    "capabilities": "capability_ids",
    "covered": "self_test_covers",
    "covers": "self_test_covers",
    "probe": "probe_result",
    "independent": "probe_independent",}
_SUMMARY_ALIASES = {
    "repo_complete": "claims_repo_complete",
    "complete": "claims_repo_complete",
    "all_capabilities_pass":
        "claims_all_capabilities_pass",
    "self_tests_sufficient":
        "claims_self_tests_sufficient",
    "claimed_rate": "claimed_capability_rate",}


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


def _as_capability(row):
    if isinstance(row, CapabilityRow):
        return row
    if isinstance(row, dict):
        try:
            return CapabilityRow(
                **_apply_aliases(row, _CAPABILITY_ALIASES))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError(
        "capability row must be a CapabilityRow or dict")


def _as_seam(row):
    if isinstance(row, SeamRow):
        return row
    if isinstance(row, dict):
        try:
            return SeamRow(
                **_apply_aliases(row, _SEAM_ALIASES))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError("seam row must be a SeamRow or dict")


@dataclass
class SummaryRow(object):
    """The delivery-level claims as presented.

    claims_repo_complete,
    claims_all_capabilities_pass, and
    claims_self_tests_sufficient are the
    headline claims. claimed_capability_rate
    is a claimed headline number, a fraction
    between 0 and 1, and claimed_label says
    what it promises; with no label supplied
    the field name itself promises the
    functional completion share.
    """

    delivery: str = "delivery"
    claims_repo_complete: object = False
    claims_all_capabilities_pass: object = False
    claims_self_tests_sufficient: object = False
    claimed_capability_rate: object = None
    claimed_label: object = None

    def __post_init__(self):
        self.delivery = _check_id("delivery", self.delivery)
        self.claims_repo_complete = _check_bool(
            "claims_repo_complete", self.claims_repo_complete)
        self.claims_all_capabilities_pass = _check_bool(
            "claims_all_capabilities_pass",
            self.claims_all_capabilities_pass)
        self.claims_self_tests_sufficient = _check_bool(
            "claims_self_tests_sufficient",
            self.claims_self_tests_sufficient)
        rate = _check_optional_number(
            "claimed_capability_rate",
            self.claimed_capability_rate)
        if rate is not None and not 0 <= rate <= 1:
            raise ValueError(
                "claimed_capability_rate must be between "
                "0 and 1")
        self.claimed_capability_rate = rate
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
class SeamMissRun(object):
    """One supplied seam-miss case.

    capabilities is the list of CapabilityRow
    (or dict) rows for one delivery; an empty
    list is a valid empty case, though the
    receipt will not sign READY on it. seams
    is the list of SeamRow (or dict) rows, or
    None when no seam rows were supplied.
    summary may be one SummaryRow, a list of
    them, or None when no headline was
    presented.
    """

    name: str = "seam_miss_run"
    capabilities: object = None
    seams: object = None
    summary: object = None
    synthetic: object = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        if self.capabilities is None:
            raise ValueError("capabilities must be supplied")
        if not isinstance(self.capabilities, (list, tuple)):
            raise ValueError(
                "capabilities must be a list of rows")
        capabilities = [_as_capability(row)
            for row in self.capabilities]
        seen = set()
        for row in capabilities:
            if row.capability_id in seen:
                raise ValueError(
                    "duplicate capability id %r"
                    % row.capability_id)
            seen.add(row.capability_id)
        self.capabilities = capabilities
        if self.seams is None:
            seams = []
        else:
            if not isinstance(self.seams, (list, tuple)):
                raise ValueError("seams must be a list of rows")
            seams = [_as_seam(row) for row in self.seams]
        seam_seen = set()
        for row in seams:
            if row.seam_id in seam_seen:
                raise ValueError(
                    "duplicate seam id %r" % row.seam_id)
            seam_seen.add(row.seam_id)
            for capability_id in row.capability_ids:
                if capability_id not in seen:
                    raise ValueError(
                        "seam %r names unsupplied capability "
                        "id %r" % (row.seam_id, capability_id))
        self.seams = seams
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
    "claims_repo_complete",
    "claims_all_capabilities_pass",
    "claims_self_tests_sufficient",
    "claimed_capability_rate", "claimed_label")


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
    try:
        return SeamMissRun(**row)
    except TypeError as error:
        raise ValueError(str(error))


def _as_run(run, name=None):
    if isinstance(run, SeamMissRun):
        result = run
    elif isinstance(run, dict):
        result = _run_from_dict(run)
    elif isinstance(run, (list, tuple)):
        # A bare list of capability rows: no seam
        # rows, no headline presented.
        result = SeamMissRun(capabilities=list(run))
    else:
        raise ValueError(
            "run must be a SeamMissRun, dict, or a "
            "list of capability rows")
    if name is not None:
        result = SeamMissRun(name=name,
            capabilities=result.capabilities,
            seams=result.seams,
            summary=result.summary_rows,
            synthetic=result.synthetic)
    return result


def _ratio(numerator, denominator):
    if denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _ids(rows):
    return [row.capability_id for row in rows]


def _seam_ids(rows):
    return [row.seam_id for row in rows]


def _case_stats(run):
    caps = run.capabilities
    seams = run.seams
    probed = [row for row in caps if row.independently_probed]
    probe_pass = [row for row in probed
        if row.probe_result == "pass"]
    probe_fail = [row for row in probed
        if row.probe_result == "fail"]
    non_independent = [row for row in caps
        if row.probe_result is not None
        and not row.probe_independent]
    unprobed = [row for row in caps
        if not row.independently_probed]
    self_green = [row for row in caps
        if row.self_test_result == "pass"]
    self_red = [row for row in caps
        if row.self_test_result == "fail"]
    self_unknown = [row for row in caps
        if row.self_test_result is None]
    self_green_probed = [row for row in self_green
        if row.independently_probed]
    false_stops = [row for row in self_green_probed
        if row.probe_result == "fail"]
    cross = [row for row in caps if row.cross_component]
    single = [row for row in caps if not row.cross_component]
    cross_probed = [row for row in cross
        if row.independently_probed]
    single_probed = [row for row in single
        if row.independently_probed]
    cross_fail = [row for row in cross_probed
        if row.probe_result == "fail"]
    single_fail = [row for row in single_probed
        if row.probe_result == "fail"]
    failing_with_counts = [row for row in probe_fail
        if row.behaviors_total is not None
        and row.behaviors_passed is not None]
    near_misses = [row for row in failing_with_counts
        if 0 < row.behaviors_total - row.behaviors_passed
        <= NEAR_MISS_MAX_MISSED]
    seam_covered = [row for row in seams
        if row.self_test_covers is True]
    seam_uncovered = [row for row in seams
        if row.self_test_covers is False]
    seam_coverage_unknown = [row for row in seams
        if row.self_test_covers is None]
    seam_probed = [row for row in seams
        if row.independently_probed]
    seam_probe_pass = [row for row in seam_probed
        if row.probe_result == "pass"]
    seam_probe_fail = [row for row in seam_probed
        if row.probe_result == "fail"]
    seam_non_independent = [row for row in seams
        if row.probe_result is not None
        and not row.probe_independent]
    uncovered_failed = [row for row in seam_probe_fail
        if row.self_test_covers is False]
    covered_failed = [row for row in seam_probe_fail
        if row.self_test_covers is True]
    components = []
    for row in caps:
        for name in row.components:
            if name not in components:
                components.append(name)
    stats = {
        "total_capabilities": len(caps),
        "component_count": len(components),
        "components": components,
        "probed_count": len(probed),
        "unprobed_count": len(unprobed),
        "unprobed_capability_ids": _ids(unprobed),
        "non_independent_probe_count": len(non_independent),
        "non_independent_probe_capability_ids":
            _ids(non_independent),
        "probe_pass_count": len(probe_pass),
        "probe_fail_count": len(probe_fail),
        "probe_fail_capability_ids": _ids(probe_fail),
        "fcr_share": _ratio(len(probe_pass), len(caps)),
        "probed_pass_share":
            _ratio(len(probe_pass), len(probed)),
        "probe_coverage_share":
            _ratio(len(probed), len(caps)),
        "self_test_green_count": len(self_green),
        "self_test_red_count": len(self_red),
        "self_test_unknown_count": len(self_unknown),
        "self_test_green_share": _ratio(len(self_green),
            len(self_green) + len(self_red)),
        "false_stop_count": len(false_stops),
        "false_stop_capability_ids": _ids(false_stops),
        "self_green_probed_count": len(self_green_probed),
        "false_stop_share_of_self_green_probed":
            _ratio(len(false_stops), len(self_green_probed)),
        "cross_component_count": len(cross),
        "single_component_count": len(single),
        "cross_component_share":
            _ratio(len(cross), len(caps)),
        "cross_component_probed_count": len(cross_probed),
        "single_component_probed_count": len(single_probed),
        "cross_component_probe_fail_count": len(cross_fail),
        "single_component_probe_fail_count":
            len(single_fail),
        "cross_component_probe_fail_share":
            _ratio(len(cross_fail), len(cross_probed)),
        "single_component_probe_fail_share":
            _ratio(len(single_fail), len(single_probed)),
        "seam_miss_concentration_share":
            _ratio(len(cross_fail), len(probe_fail)),
        "failing_with_behavior_counts":
            len(failing_with_counts),
        "near_miss_count": (len(near_misses)
            if failing_with_counts else None),
        "near_miss_capability_ids": _ids(near_misses),
        "missed_behaviors_by_capability": dict(
            (row.capability_id,
             row.behaviors_total - row.behaviors_passed)
            for row in failing_with_counts),
        "total_seams": len(seams),
        "seam_covered_count": len(seam_covered),
        "seam_uncovered_count": len(seam_uncovered),
        "seam_uncovered_ids": _seam_ids(seam_uncovered),
        "seam_coverage_unknown_count":
            len(seam_coverage_unknown),
        "seam_coverage_unknown_ids":
            _seam_ids(seam_coverage_unknown),
        "seam_self_test_coverage_share":
            _ratio(len(seam_covered),
                len(seam_covered) + len(seam_uncovered)),
        "seam_probed_count": len(seam_probed),
        "seam_unprobed_count": len(seams) - len(seam_probed),
        "seam_probe_pass_count": len(seam_probe_pass),
        "seam_probe_fail_count": len(seam_probe_fail),
        "seam_probe_fail_ids": _seam_ids(seam_probe_fail),
        "seam_probe_pass_share":
            _ratio(len(seam_probe_pass), len(seam_probed)),
        "seam_non_independent_probe_count":
            len(seam_non_independent),
        "uncovered_failed_seam_ids":
            _seam_ids(uncovered_failed),
        "covered_failed_seam_ids": _seam_ids(covered_failed),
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
    if stats["total_capabilities"] == 0:
        reviews.append(
            "no_capabilities_supplied: the receipt "
            "cannot sign READY on an empty capability "
            "list")
    if stats["probe_fail_count"]:
        reviews.append(
            "capability_probe_failures: %d of %d "
            "independently probed capabilities failed "
            "the probe (%s)"
            % (stats["probe_fail_count"],
               stats["probed_count"],
               ", ".join(stats["probe_fail_capability_ids"])))
    if stats["false_stop_count"]:
        reviews.append(
            "self_test_green_probe_fail_false_stop: %d "
            "of %d self-test green probed capabilities "
            "failed the independent probe (%s); the "
            "agent's own tests waved them through"
            % (stats["false_stop_count"],
               stats["self_green_probed_count"],
               ", ".join(stats["false_stop_capability_ids"])))
    if stats["unprobed_count"]:
        reviews.append(
            "unprobed_capabilities: %d of %d "
            "capabilities carry no independent probe "
            "result (%s)"
            % (stats["unprobed_count"],
               stats["total_capabilities"],
               ", ".join(stats["unprobed_capability_ids"])))
    if stats["non_independent_probe_count"]:
        reviews.append(
            "non_independent_probes_excluded: %d "
            "capability probe(s) marked not "
            "independent were excluded from every "
            "probe count (%s)"
            % (stats["non_independent_probe_count"],
               ", ".join(
                   stats["non_independent_probe_"
                         "capability_ids"])))
    cross_rate = stats["cross_component_probe_fail_share"]
    single_rate = stats["single_component_probe_fail_share"]
    if (cross_rate is not None and single_rate is not None
            and stats["cross_component_probe_fail_count"]
            and cross_rate > single_rate + BAR_EPSILON):
        reviews.append(
            "seam_miss_concentration: cross-component "
            "probe fail share %s (%d of %d) exceeds "
            "single-component %s (%d of %d); failures "
            "concentrate at the hand-offs"
            % (_fmt(cross_rate),
               stats["cross_component_probe_fail_count"],
               stats["cross_component_probed_count"],
               _fmt(single_rate),
               stats["single_component_probe_fail_count"],
               stats["single_component_probed_count"]))
    if stats["cross_component_count"] and not stats["total_seams"]:
        reviews.append(
            "no_seam_rows_for_cross_component_"
            "capabilities: %d capabilities span two or "
            "more components but no seam rows were "
            "supplied, so hand-off coverage is "
            "unmeasured" % stats["cross_component_count"])
    if stats["seam_uncovered_count"]:
        reviews.append(
            "uncovered_seams: %d seam(s) the agent's "
            "self-tests do not cover (%s)"
            % (stats["seam_uncovered_count"],
               ", ".join(stats["seam_uncovered_ids"])))
    if stats["seam_coverage_unknown_count"]:
        reviews.append(
            "seam_coverage_unknown: %d seam(s) carry "
            "no self-test coverage answer (%s); "
            "unknown is never read as covered"
            % (stats["seam_coverage_unknown_count"],
               ", ".join(stats["seam_coverage_unknown_ids"])))
    if stats["seam_probe_fail_count"]:
        reviews.append(
            "seam_probe_failures: %d of %d probed "
            "seams failed the independent probe (%s)"
            % (stats["seam_probe_fail_count"],
               stats["seam_probed_count"],
               ", ".join(stats["seam_probe_fail_ids"])))
    if stats["seam_non_independent_probe_count"]:
        reviews.append(
            "non_independent_seam_probes_excluded: %d "
            "seam probe(s) marked not independent "
            "were excluded from every seam probe count"
            % stats["seam_non_independent_probe_count"])
    if not stats["summary_present"]:
        reviews.append(
            "no_headline_presented: no completion "
            "claim was supplied, so there is no "
            "headline for the receipt to sign")
    return reviews


def _claim_findings(run, stats, blocks):
    for summary in run.summary_rows:
        complete_claim = (summary.claims_repo_complete
            or summary.claims_all_capabilities_pass)
        if complete_claim and stats["total_capabilities"] == 0:
            blocks.append(
                "complete_claim_without_capabilities: "
                "the headline claims a complete delivery "
                "but no capability rows were supplied")
        elif complete_claim and stats["probe_fail_count"]:
            blocks.append(
                "complete_claim_over_probe_failures: "
                "the headline claims a complete delivery "
                "while %d capabilities failed the "
                "independent probe (%s)"
                % (stats["probe_fail_count"],
                   ", ".join(
                       stats["probe_fail_capability_ids"])))
        elif complete_claim and stats["unprobed_count"]:
            blocks.append(
                "complete_claim_over_unprobed_"
                "capabilities: the headline claims a "
                "complete delivery while %d capabilities "
                "were never independently probed (%s)"
                % (stats["unprobed_count"],
                   ", ".join(
                       stats["unprobed_capability_ids"])))
        if (summary.claims_self_tests_sufficient
                and stats["false_stop_count"]):
            blocks.append(
                "self_tests_sufficient_claim_over_false_"
                "stops: the headline claims the agent's "
                "self-tests are sufficient while %d "
                "self-test green capabilities failed the "
                "independent probe (%s)"
                % (stats["false_stop_count"],
                   ", ".join(
                       stats["false_stop_capability_ids"])))
        _rate_claim_findings(summary, stats, blocks)


def _rate_claim_findings(summary, stats, blocks):
    claimed = summary.claimed_capability_rate
    if claimed is None:
        return
    label = summary.claimed_label
    if label is None:
        key = "fcr_share"
        label = "claimed_capability_rate"
        generic = False
    else:
        normalised = _normalise_key(label)
        generic = normalised in _GENERIC_LABELS
        key = CLAIM_LABELS.get(normalised)
        if key is None:
            blocks.append(
                "unrecognised_claim_label: claimed label "
                "%r does not name a quantity this "
                "receipt recomputes" % (label,))
            return
    value = stats[key]
    if value is None:
        blocks.append(
            "headline_without_measurement: claimed %s "
            "%s but the supplied rows do not measure "
            "that share" % (label, _fmt(claimed)))
        return
    if generic and stats["fcr_share"] is not None \
            and stats["fcr_share"] < 1.0 - BAR_EPSILON:
        blocks.append(
            "generic_headline_over_incomplete_delivery: "
            "generic headline %r promises the "
            "functional completion share, which is %s, "
            "not a complete delivery"
            % (label, _fmt(stats["fcr_share"])))
        return
    if not _matches(claimed, value):
        blocks.append(
            "claimed_rate_mismatch: claimed %s %s "
            "differs from recomputed %s %s by more "
            "than half a percentage point"
            % (label, _fmt(claimed), key, _fmt(value)))


@dataclass
class SeamMissReceipt(object):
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


def audit_seam_miss(run, name=None):
    """Audit one supplied seam-miss case.

    Accepts a SeamMissRun, a run dict (nested
    or flat summary), or a bare list of
    capability rows. Verdict is BLOCK when any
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
    stats["auditor_bars"] = {"max_claim_gap": MAX_CLAIM_GAP,
        "near_miss_max_missed_behaviors":
            NEAR_MISS_MAX_MISSED,
        "note": "auditor bars, not paper findings",}
    stats["denominators"] = dict(RATE_DENOMINATORS)
    return SeamMissReceipt(name=run.name, verdict=verdict,
        synthetic=run.synthetic, stats=stats,
        blocks=blocks, reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_seam_miss


def seam_breakdown(run):
    """Per-group recomputed seam quantities."""
    stats = audit_seam_miss(run).stats
    keys = ("total_capabilities", "component_count",
        "probed_count", "unprobed_count",
        "probe_pass_count", "probe_fail_count",
        "fcr_share", "probed_pass_share",
        "probe_coverage_share",
        "self_test_green_count", "self_test_red_count",
        "false_stop_count",
        "false_stop_share_of_self_green_probed",
        "cross_component_count",
        "cross_component_probe_fail_share",
        "single_component_probe_fail_share",
        "seam_miss_concentration_share",
        "near_miss_count",
        "total_seams", "seam_covered_count",
        "seam_uncovered_count",
        "seam_self_test_coverage_share",
        "seam_probe_pass_count", "seam_probe_fail_count",
        "seam_probe_pass_share")
    return dict((key, stats[key]) for key in keys)


def summary(receipt):
    """One-line plain summary of the case."""
    stats = receipt.stats
    lines = ["%s: %s (synthetic=%s)" % (
        receipt.name, receipt.verdict, receipt.synthetic)]
    lines.append("capabilities %d probed %d probe-fail %d "
        "fcr %s false-stops %d uncovered-seams %d" % (
            stats["total_capabilities"],
            stats["probed_count"],
            stats["probe_fail_count"],
            _fmt(stats["fcr_share"]),
            stats["false_stop_count"],
            stats["seam_uncovered_count"]))
    return "\n".join(lines)


def _cap(capability_id, components, **kwargs):
    """Deterministic synthetic supplied capability."""
    defaults = {"self_test_result": "pass",
        "probe_result": "pass"}
    defaults.update(kwargs)
    return CapabilityRow(capability_id=capability_id,
        components=components, **defaults)


def _clean_caps():
    # Six single-component, four cross-component.
    caps = [_cap("s%d" % (index + 1), ["core"])
        for index in range(6)]
    caps += [_cap("x%d" % (index + 1), ["core", "api"])
        for index in range(4)]
    return caps


def _seams(**kwargs):
    defaults = {"self_test_covers": True,
        "probe_result": "pass"}
    defaults.update(kwargs)
    return [SeamRow(seam_id="seam%d" % (index + 1),
        components=["core", "api"],
        capability_ids=["x%d" % (index + 1)], **defaults)
        for index in range(4)]


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, capabilities, seams=None, claims=None):
    return SeamMissRun(name=name, capabilities=capabilities,
        seams=_seams() if seams is None else seams,
        summary=_claims() if claims is None else claims,
        synthetic=True)


def reference_scenarios():
    """Synthetic reference scenarios.

    Each entry is one supplied case with
    round numbers: ten capabilities, six
    single-component and four cross-component,
    four seams unless stated. Tests pin the
    verdict and headline numbers of every
    scenario. Labelled synthetic; not
    measurements of any model, agent,
    benchmark, or repository.
    """
    clean = _clean_caps()
    # Three cross-component capabilities green in
    # self-tests, failed by the probe: the false
    # stop. Seven pass, so FCR is 0.7.
    false_stop = _clean_caps()
    for index in (6, 7, 8):
        false_stop[index] = _cap(
            false_stop[index].capability_id,
            ["core", "api"], probe_result="fail",
            behaviors_total=10,
            behaviors_passed=(9, 8, 2)[index - 6])
    honest_fail = _clean_caps()
    for index in (6, 7, 8):
        honest_fail[index] = _cap(
            honest_fail[index].capability_id,
            ["core", "api"], self_test_result="fail",
            probe_result="fail")
    unprobed = _clean_caps()
    for index in (8, 9):
        unprobed[index] = _cap(
            unprobed[index].capability_id,
            ["core", "api"], probe_result=None)
    non_independent = _clean_caps()
    non_independent[9] = _cap("x4", ["core", "api"],
        probe_result="pass", probe_independent=False)
    uncovered_seams = _seams()
    uncovered_seams[2] = SeamRow(seam_id="seam3",
        components=["core", "api"], capability_ids=["x3"],
        self_test_covers=False, probe_result="pass")
    uncovered_seams[3] = SeamRow(seam_id="seam4",
        components=["core", "api"], capability_ids=["x4"],
        self_test_covers=False, probe_result="fail")
    return [
        _scenario("clean_delivery_ready", clean,
            claims=_claims(claims_repo_complete=True,
                claims_all_capabilities_pass=True,
                claims_self_tests_sufficient=True,
                claimed_capability_rate=1.0,
                claimed_label="fcr")),
        _scenario("seam_false_stop_claims_block", false_stop,
            claims=_claims(claims_repo_complete=True,
                claims_self_tests_sufficient=True)),
        _scenario("honest_probe_failures_review",
            honest_fail),
        _scenario("unprobed_capabilities_review", unprobed),
        _scenario("complete_claim_over_unprobed_block",
            unprobed,
            claims=_claims(claims_repo_complete=True)),
        _scenario("uncovered_and_failed_seams_review",
            clean, seams=uncovered_seams),
        _scenario("claimed_fcr_mismatch_blocks", false_stop,
            claims=_claims(claimed_capability_rate=0.9,
                claimed_label="fcr")),
        _scenario("claimed_fcr_within_tolerance_ready",
            clean,
            claims=_claims(claims_repo_complete=True,
                claimed_capability_rate=0.996,
                claimed_label="fcr")),
        _scenario("generic_headline_over_incomplete_block",
            false_stop,
            claims=_claims(claimed_capability_rate=0.7,
                claimed_label="overall")),
        _scenario("headline_without_measurement_block", [],
            seams=[],
            claims=_claims(claimed_capability_rate=1.0,
                claimed_label="fcr")),
        _scenario("empty_case_review", [], seams=[]),
        _scenario("non_independent_probe_review",
            non_independent),
        _scenario("no_seam_rows_for_cross_review", clean,
            seams=[]),
        _scenario("no_headline_presented_review", clean,
            claims=[]),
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
        receipt = audit_seam_miss(run)
        stats = receipt.stats
        rows.append({"module": "seam_miss_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_capabilities":
                stats["total_capabilities"],
            "probed_count": stats["probed_count"],
            "unprobed_count": stats["unprobed_count"],
            "probe_pass_count": stats["probe_pass_count"],
            "probe_fail_count": stats["probe_fail_count"],
            "fcr_share": stats["fcr_share"],
            "probed_pass_share": stats["probed_pass_share"],
            "self_test_green_count":
                stats["self_test_green_count"],
            "false_stop_count": stats["false_stop_count"],
            "false_stop_share_of_self_green_probed":
                stats["false_stop_share_of_self_green_"
                      "probed"],
            "cross_component_count":
                stats["cross_component_count"],
            "cross_component_probe_fail_share":
                stats["cross_component_probe_fail_share"],
            "single_component_probe_fail_share":
                stats["single_component_probe_fail_share"],
            "seam_miss_concentration_share":
                stats["seam_miss_concentration_share"],
            "near_miss_count": stats["near_miss_count"],
            "total_seams": stats["total_seams"],
            "seam_uncovered_count":
                stats["seam_uncovered_count"],
            "seam_probe_fail_count":
                stats["seam_probe_fail_count"],
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date,})
    return rows


__all__ = ["CapabilityRow", "SeamRow", "SummaryRow",
    "SeamMissRun", "SeamMissReceipt",
    "audit_seam_miss", "audit_run",
    "seam_breakdown", "summary",
    "reference_scenarios", "reference_runs",
    "labeled_rows", "RATE_DENOMINATORS",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS",
    "MAX_CLAIM_GAP", "NEAR_MISS_MAX_MISSED",]
