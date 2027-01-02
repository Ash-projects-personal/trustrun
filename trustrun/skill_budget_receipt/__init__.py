"""Skill budget receipt.

Prior art, credited, not claimed. Alperovich (Dec 2026, as recorded in the
project queue) measured installed agent skills silently stopping being
selected as a library grows: 7,590 runs, Haiku selection falling from 82%
alone to 11% at 1,020 skills, Codex listing 317 of 1,020 skills, and Claude
Code showing 19 descriptions. Chen et al., "Optimal Skill Selection for LLM
Agents with Provable Bicriteria Guarantees" (arXiv:2608.19993), owns budgeted
skill selection with a submodular benefit, a token penalty, and the BPS
algorithm, and notes Codex allots skill metadata at most 2% of the context
window. "Lost in Implicit Routing" measured loaded-skill recall falling from
73.6% to 27.4% as irrelevant skills grew from 0 to 1,000, with preselection
comparisons. AgentPatterns skill loadout curation and the drskill scanner
own effective-skill-set reporting with token counts, and Codex description
shortening as the catalog grows is harness behaviour, credited here.
Claude Code listing budgets of about 1% of the context window, descriptions
dropped least-invoked first, and a per-entry description plus when_to_use
cap of 1,536 chars, Codex budgets up to 2% or 8,000 chars with descriptions
shortened before skills are omitted, and the Agent Skills specification's
progressive disclosure at about 100 tokens of metadata per skill are also
credited, not claimed. Fitting Room, SkillRouter, and ROUTR own pick-checking
and routing. None of that work is claimed here, no figure above enters the
math, and this module is not another router, picker, or benchmark. The
novelty verdict is PARTIAL; only the narrowed slice below is claimed.

The unclaimed slice built here is the open, deterministic, per-skill
truncation-forensics and fixed-budget allocation receipt over supplied rows
only. One run supplies skill rows (whether each skill is installed, how the
harness listing showed it, description and listed character counts, whether
it was relevant to the task set, whether the agent selected it, a keep-first
priority rank, and an invocation count), a stated listing budget and
per-entry cap, and any headline claims. The receipt never runs an agent,
never lists skills itself, never selects or recommends skills, and never
treats the credited figures above as expected rates. What it recomputes is
the arithmetic a skill-listing headline has to survive: how many installed
skills were full-listed, truncated, name-only, or omitted, how much of the
description text survived listing, headroom or excess against the stated
budget, per-entry cap violations, whether relevant skills stayed visible
and were selected at each listing status, and what a fixed budget would
have kept whole under the stated priority order. When a quantity is
unmeasured, the claims that need it block by name instead of passing on a
guessed zero.

Counting bases, stated once. A skill row carries skill_id (required,
unique), installed (True, False, or None), listing_status ("full",
"truncated", "name_only", or "omitted", or None when unstated; shortened
reads as truncated, names_only reads as name_only, dropped and absent read
as omitted, listed reads as full), description_chars (the full description
length, a non-negative integer or None), listed_chars (the characters
actually shown, a non-negative integer or None, never above
description_chars when both are stated), relevant (True, False, or None:
needed for the task set), selected (True, False, or None: the agent
actually selected it), priority_rank (a positive integer or None, 1 means
keep first under budget), and invocations (a non-negative integer or
None). Listing counts and rates run over installed skills. Invisible means
omitted or name_only: no description text is shown, so the skill cannot be
matched on its description. Visible means full or truncated: at least part
of the description is shown. Description retention is listed characters
over description characters. Total listed characters sum listed_chars over
installed skills. Budget headroom is the stated listing_budget_chars minus
total listed characters; excess is the amount beyond it. A per-entry cap
violation is an installed skill whose listed_chars exceed the stated
per_entry_cap_chars. Selection rates run over relevant installed skills,
split by listing status, with name_only and omitted combined as the
invisible split. The fixed-budget allocation is arithmetic under the
stated priority, not a recommendation engine: installed skills are taken
in priority_rank order, ties broken by skill_id so the result is
deterministic, each at its full description_chars cost, keeping the
highest-priority prefix that fits whole inside listing_budget_chars; the
first skill that does not fit and every lower-priority skill after it are
excluded, even if a smaller later skill would have fit, because dropping a
higher-priority skill to keep a lower-priority one would invert the stated
priority. The allocation is compared with the actual listing by counting
skills full-listed outside the allocation and allocated skills not
full-listed. Aggregate rates and totals are None when the denominator
subset is empty or when any row in the stated subset is unmeasured for that
quantity, because a partial denominator dressed as a rate is how silent
truncation gets understated; measured variants over measured rows only are
reported separately under their own names. Allocation quantities are None
when no budget is stated or when any installed skill lacks a priority rank
or a description length, never guessed. Unmeasured is None, never zero and
never guessed. Duplicate skill ids are rejected, because per-skill
accounting needs unique rows. A claim naming a skill id that was not
supplied blocks by name, because the claim was presented and the receipt
judges it.

Headline checks block by name, and independent reasons stack, so one claim
can carry several named blocks. An all-skills-visible claim (also read as
every-installed-skill-listed) blocks per installed skill omitted or
name-only, per installed skill with listing status unstated, per row with
installed unstated, and when no installed skills were supplied; a truncated
skill is still visible, so truncation alone does not block it. A
no-truncation claim blocks per installed skill truncated, per installed
skill with listing status unstated, per row with installed unstated, and
when no installed skills were supplied. A within-listing-budget claim
blocks when no budget was stated, when no installed skills were supplied,
per installed skill with listed_chars unmeasured, per row with installed
unstated, and when total listed characters exceed the stated budget. A
relevant-skills-visible claim is stricter: it blocks per relevant skill
not full-listed (truncated, name-only, or omitted), per relevant skill
with listing status unstated, per relevant skill not installed or with
installed unstated, and when no relevant skills were supplied. A per-skill
visible claim blocks for an unknown skill id, a skill not installed or with
installed unstated, an omitted or name-only listing, or an unstated listing
status; truncated passes, because part of the description is shown. A
per-skill selected-rightly claim blocks for an unknown skill id, a skill
not selected or with selected unstated, a skill stated not relevant or with
relevance unstated, and a selected skill that was omitted. An omitted-rate
cap claim (a claimed maximum omitted share of installed skills) blocks when
the recomputed rate exceeds the cap beyond tolerance or is unmeasured. A
full-listing-rate floor claim blocks when the recomputed full-listing rate
falls below the floor beyond tolerance or is unmeasured. A claimed headline
value blocks when its label names no quantity this receipt recomputes,
when the named quantity is unmeasured, or when the value differs from the
recomputed one beyond tolerance. Generic headline labels (safe, reliable,
calibrated, scalable, production_ready, and similar) always block, because
they name no recomputed quantity. Malformed claims raise, because a claim
that cannot be read cannot be judged. Tolerances are auditor bars set here,
not figures from any paper, harness, or standard: counts and character
totals are compared exactly, and a claimed share, rate, cap, or floor may
differ by at most half a percentage point (0.005).

Structural findings need no claim. A relevant installed skill omitted
blocks outright, named per skill, because a skill the task set needs was
not in the listing at all. A relevant installed skill listed name-only
blocks outright, named per skill, because it cannot auto-trigger on a
description it does not show. Total listed characters over the stated
budget block, because the budget was the listing promise and the supplied
rows break it; known listed characters already over budget block even when
other rows are unmeasured. A per-entry cap violation blocks per skill. A
selected skill that was omitted blocks per skill, because the supplied rows
contradict each other. A selected skill stated not installed blocks per
skill on the same basis. Reviews cover the rest: an empty run, no installed
skills supplied at all, no listing budget stated, an installed skill with
listing status unstated, a relevant skill truncated (visible but
shortened), an installed skill never selected with invocations unstated (so
disuse cannot be told apart from a missing count), a row with installed
unstated, a relevant skill not installed, an installed skill with
description or listed characters unmeasured, and an actual listing that
differs from the fixed-budget allocation under the stated priority. A
truncated irrelevant skill inside budget draws no finding on its own; the
budget is the tolerance the run chose. Invalid input raises rather than
blocking: duplicate skill ids, a missing skill id, an unrecognised listing
status, non-boolean installed, relevant, or selected values, a negative or
non-integer character, invocation, or budget count, a non-positive priority
rank or per-entry cap, listed_chars above description_chars, a cap or floor
outside 0 to 1, and malformed claims all raise ValueError.

Verdicts are BLOCK when any block fired, REVIEW when no block fired but a
review did, and READY only when neither fired. READY means the supplied
rows and claims are internally consistent on the stated bases. It does not
mean the agent will select the right skills in production; the rows are
only as good as whoever supplied them.
"""

import math

__all__ = [ "SkillRow", "SummaryRow", "SkillBudgetRun",
    "SkillBudgetReceipt", "audit_skill_budget",
    "audit_run", "skill_budget_breakdown", "summary",
    "reference_scenarios", "reference_runs", "labeled_rows",
    "QUANTITY_BASES", "PRIOR_ART_REGISTRY", "CLAIM_LABELS",
    "GENERIC_LABELS", "MAX_SHARE_GAP", "MAX_POINT_GAP",
    "POINT_GAP_FRACTION",
]

# Auditor bars, set here. Not paper figures, not harness
# values. Counts and character totals compare exactly;
# shares get the slack stated in the module docstring.
MAX_SHARE_GAP = 0.005
MAX_POINT_GAP = 0.1
POINT_GAP_FRACTION = 0.01

GENERIC_LABELS = frozenset([ "success", "overall", "headline", "score", "result",
    "safe", "safety", "reliable", "reliability", "secure",
    "security", "calibrated", "calibration", "robust",
    "robustness", "trusted", "trust", "best_in_class",
    "coverage", "total", "value", "impact", "ready",
    "scalable", "scalability", "production_ready",
    "all_skills_visible", "no_truncation", "proven",
    "selection_score",
])

CLAIM_LABELS = { 'total_skills': 'skill rows supplied',
    'installed_count': 'rows stated installed',
    'not_installed_count': 'rows stated not installed',
    'installed_unstated_count': 'rows with installed unstated',
    'installed_full_count': 'installed skills full-listed',
    'installed_truncated_count': 'installed skills truncated',
    'installed_name_only_count': 'installed skills listed name-only',
    'installed_omitted_count': 'installed skills omitted',
    'installed_listing_status_unstated_count': 'installed skills with listing status unstated',
    'invisible_count': 'installed skills omitted or name-only',
    'visible_count': 'installed skills full or truncated',
    'omitted_rate': 'omitted over installed, None when no installed skills or any installed listing status unstated',
    'omitted_rate_measured': 'omitted rate over installed skills with listing status stated only',
    'name_only_rate': 'name-only over installed, None on the same basis as omitted_rate',
    'name_only_rate_measured': 'name-only rate over installed skills with listing status stated only',
    'truncated_rate': 'truncated over installed, None on the same basis as omitted_rate',
    'truncated_rate_measured': 'truncated rate over installed skills with listing status stated only',
    'full_listing_rate': 'full-listed over installed, None on the same basis as omitted_rate',
    'full_listing_rate_measured': 'full-listing rate over installed skills with listing status stated only',
    'invisible_rate': 'invisible over installed, None on the same basis as omitted_rate',
    'invisible_rate_measured': 'invisible rate over installed skills with listing status stated only',
    'description_retention_share': 'listed over description characters for installed skills, None when none installed, any installed row unmeasured for either count, or no description characters',
    'description_retention_share_measured': 'retention share over installed rows with both character counts stated only',
    'total_description_chars': 'description characters over installed skills, None when any installed row unmeasured for it',
    'total_description_chars_measured': 'description characters over installed rows with the count stated only',
    'total_listed_chars': 'listed characters over installed skills, None when any installed row unmeasured for it',
    'total_listed_chars_measured': 'listed characters over installed rows with the count stated only',
    'listing_budget_chars': 'stated listing budget in characters, an input and not a measurement',
    'budget_headroom_chars': 'budget minus total listed characters, None when no budget stated or total listed unmeasured',
    'budget_excess_chars': 'listed characters beyond the budget, None on the same basis as headroom',
    'per_entry_cap_chars': 'stated per-entry cap in characters, an input and not a measurement',
    'per_entry_cap_violation_count': 'installed skills with listed_chars over the stated cap, known count, None when no cap stated',
    'per_entry_cap_unmeasured_count': 'installed skills with listed_chars unmeasured against a stated cap, None when no cap stated',
    'max_listed_chars_measured': 'largest stated listed_chars among installed skills',
    'relevant_count': 'rows stated relevant',
    'relevant_installed_count': 'relevant rows stated installed',
    'relevant_not_installed_count': 'relevant rows stated not installed',
    'relevant_installed_unstated_count': 'relevant rows with installed unstated',
    'relevant_full_count': 'relevant installed skills full-listed',
    'relevant_truncated_count': 'relevant installed skills truncated',
    'relevant_name_only_count': 'relevant installed skills listed name-only',
    'relevant_omitted_count': 'relevant installed skills omitted',
    'relevant_listing_status_unstated_count': 'relevant installed skills with listing status unstated',
    'relevant_invisible_count': 'relevant installed skills omitted or name-only',
    'relevant_selected_count': 'relevant installed skills selected',
    'relevant_not_selected_count': 'relevant installed skills stated not selected',
    'relevant_selected_unstated_count': 'relevant installed skills with selected unstated',
    'relevant_selection_rate': 'selected over relevant installed, None when none such or any selected unstated',
    'relevant_selection_rate_measured': 'relevant selection rate over stated selected values only',
    'relevant_full_selection_rate': 'selection rate among relevant full-listed skills, None when subset empty or any selected in it unstated',
    'relevant_full_selection_rate_measured': 'relevant full-listed selection rate over stated selected values only',
    'relevant_truncated_selection_rate': 'selection rate among relevant truncated skills, None on the same basis as the full-listed split',
    'relevant_truncated_selection_rate_measured': 'relevant truncated selection rate over stated selected values only',
    'relevant_invisible_selection_rate': 'selection rate among relevant name-only or omitted skills, None on the same basis as the full-listed split',
    'relevant_invisible_selection_rate_measured': 'relevant invisible selection rate over stated selected values only',
    'selected_count': 'installed skills selected',
    'selected_but_not_relevant_count': 'installed skills selected and stated not relevant',
    'selected_relevance_unstated_count': 'installed skills selected with relevance unstated',
    'listing_status_unstated_count': 'rows with listing status unstated',
    'description_chars_unmeasured_count': 'rows with description_chars unmeasured',
    'listed_chars_unmeasured_count': 'rows with listed_chars unmeasured',
    'relevant_unstated_count': 'rows with relevance unstated',
    'selected_unstated_count': 'rows with selected unstated',
    'priority_rank_unmeasured_count': 'rows with priority_rank unmeasured',
    'invocations_unmeasured_count': 'rows with invocations unmeasured',
    'total_invocations': 'invocations over installed skills, None when any installed row unmeasured for it',
    'total_invocations_measured': 'invocations over installed rows with the count stated only',
    'allocation_fit_count': 'installed skills kept whole by the fixed-budget allocation, None when allocation unmeasured',
    'allocation_used_chars': 'full description characters used by the allocation, None when allocation unmeasured',
    'allocation_remaining_chars': 'budget characters left after the allocation, None when allocation unmeasured',
    'allocation_excluded_count': 'installed skills excluded by the allocation, None when allocation unmeasured',
    'allocation_full_listed_outside_count': 'skills full-listed outside the allocation, None when allocation unmeasured or any installed listing status unstated',
    'allocation_full_listed_outside_count_measured': 'known skills full-listed outside the allocation, None when allocation unmeasured',
    'allocation_not_full_listed_count': 'allocated skills not full-listed, None when allocation unmeasured or any allocated listing status unstated',
    'allocation_not_full_listed_count_measured': 'known allocated skills not full-listed, None when allocation unmeasured',
}

QUANTITY_BASES = dict(CLAIM_LABELS)

PRIOR_ART_REGISTRY = [ {"name": "Alperovich skill-selection measurement "
             "(Dec 2026, project queue record)",
     "owns": "7,590 runs; Haiku selection 82% alone to "
             "11% at 1,020 skills; Codex listed 317 of "
             "1,020; Claude Code showed 19 descriptions",
     "used_here": "credited anchor only; no measured "
                  "figure enters the math"},
    {"name": "Chen et al., Optimal Skill Selection for "
             "LLM Agents with Provable Bicriteria "
             "Guarantees (arXiv:2608.19993)",
     "owns": "budgeted skill selection with submodular "
             "benefit, token penalty, and the BPS "
             "algorithm; Codex skill metadata at most 2% "
             "of the context window",
     "used_here": "credited budgeted-selection framing; "
                  "this receipt only recomputes supplied "
                  "rows under a stated priority"},
    {"name": "Lost in Implicit Routing (skill routing "
             "collapse measurement)",
     "owns": "loaded-skill recall 73.6% to 27.4% as "
             "irrelevant skills grow from 0 to 1,000, "
             "with preselection comparisons",
     "used_here": "credited measurement; no recall "
                  "figure enters the math"},
    {"name": "AgentPatterns loadout curation, drskill "
             "scanner, and harness listing budgets",
     "owns": "effective skill set reporting with token "
             "counts; Codex description shortening; "
             "Claude Code about 1% of context, least-"
             "invoked dropped first, 1,536-char per-entry "
             "cap; Codex up to 2% or 8,000 chars; Agent "
             "Skills progressive disclosure at about 100 "
             "tokens of metadata per skill",
     "used_here": "credited practice and harness "
                  "behaviour; this receipt only recomputes "
                  "supplied listing rows"},
    {"name": "Fitting Room, SkillRouter, and ROUTR",
     "owns": "skill pick-checking and routing",
     "used_here": "credited routing work; this receipt "
                  "never picks or routes skills"},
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


_STATUS_ALIASES = { "full": "full", "listed": "full",
    "full_listed": "full", "truncated": "truncated",
    "shortened": "truncated", "name_only": "name_only",
    "names_only": "name_only", "omitted": "omitted",
    "dropped": "omitted", "absent": "omitted",
}


def _check_status(value):
    if value is None:
        return None
    key = _normalise_key(_check_id("listing_status", value))
    if key not in _STATUS_ALIASES:
        raise ValueError( "listing_status must be full, truncated, "
            "name_only, omitted, or None")
    return _STATUS_ALIASES[key]


def _check_count(label, value, minimum=0):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("%s must be an integer" % label)
    if value < minimum:
        raise ValueError("%s must be at least %d" % (label, minimum))
    return value


class SkillRow(object):
    """One supplied skill row.

    See module docstring for the counting bases.
    """

    _FIELDS = ( "skill_id", "installed", "listing_status",
        "description_chars", "listed_chars", "relevant",
        "selected", "priority_rank", "invocations",
    )

    def __init__(self, skill_id, installed=None, listing_status=None,
                 description_chars=None, listed_chars=None,
                 relevant=None, selected=None, priority_rank=None,
                 invocations=None):
        self.skill_id = _check_id("skill_id", skill_id)
        self.installed = _check_optional_bool("installed", installed)
        self.listing_status = _check_status(listing_status)
        self.description_chars = _check_count(
            "description_chars", description_chars)
        self.listed_chars = _check_count("listed_chars", listed_chars)
        if (self.description_chars is not None
                and self.listed_chars is not None
                and self.listed_chars > self.description_chars):
            raise ValueError( "listed_chars must not exceed "
                "description_chars")
        self.relevant = _check_optional_bool("relevant", relevant)
        self.selected = _check_optional_bool("selected", selected)
        self.priority_rank = _check_count(
            "priority_rank", priority_rank, minimum=1)
        self.invocations = _check_count("invocations", invocations)

    @property
    def is_installed(self):
        return self.installed is True

    @property
    def is_invisible(self):
        return self.listing_status in ("name_only", "omitted")

    @property
    def is_visible(self):
        return self.listing_status in ("full", "truncated")

    @property
    def retention_share(self):
        if not self.description_chars or self.listed_chars is None:
            return None
        return self.listed_chars / float(self.description_chars)

    def to_dict(self):
        return dict((field, getattr(self, field)) for field in self._FIELDS)


_SKILL_ALIASES = { "id": "skill_id", "name": "skill_id",
    "is_installed": "installed", "status": "listing_status",
    "description_length": "description_chars",
    "listed_length": "listed_chars", "shown_chars": "listed_chars",
    "is_relevant": "relevant", "was_selected": "selected",
    "priority": "priority_rank",
    "invocation_count": "invocations",
}


def _apply_aliases(row, aliases):
    out = {}
    for key, value in row.items():
        out[aliases.get(key, key)] = value
    return out


def _as_skill(row):
    if isinstance(row, SkillRow):
        return row
    if isinstance(row, dict):
        values = _apply_aliases(row, _SKILL_ALIASES)
        unknown = set(values) - set(SkillRow._FIELDS)
        if unknown:
            raise ValueError( "unknown skill fields: %s" % ", ".join(sorted(unknown)))
        if "skill_id" not in values:
            raise ValueError("skill row must name skill_id")
        return SkillRow(**values)
    raise ValueError("skill row must be a SkillRow or dict")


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
        return _check_id(label + " skill_id", claim)
    if isinstance(claim, dict):
        values = _apply_aliases(claim, _SKILL_ALIASES)
        if set(values) != {"skill_id"}:
            raise ValueError( "%s claim must name only skill_id" % label)
        return _check_id(label + " skill_id", values["skill_id"])
    if isinstance(claim, (list, tuple)) and len(claim) == 1:
        return _check_id(label + " skill_id", claim[0])
    raise ValueError("%s claim is malformed" % label)


def _check_skill_claims(value, label):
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


def _resolve_count_pair(label_a, value_a, label_b, value_b, minimum=0):
    a = _check_count(label_a, value_a, minimum=minimum)
    b = _check_count(label_b, value_b, minimum=minimum)
    if a is not None and b is not None and a != b:
        raise ValueError( "%s and %s disagree" % (label_a, label_b))
    return a if a is not None else b


def _check_share(label, value):
    share = _check_optional_number(label, value)
    if share is not None and not 0.0 <= share <= 1.0:
        raise ValueError( "%s must be a share between 0 and 1" % label)
    return share


def _merge_id_claims(first, second):
    return first + [skill_id for skill_id in second
                    if skill_id not in first]


class SummaryRow(object):
    """Headline claims, listing budget, and per-entry cap."""

    def __init__(self, claimed_value=None, claimed_label=None,
                 listing_budget_chars=None,
                 claimed_listing_budget_chars=None,
                 per_entry_cap_chars=None,
                 claimed_per_entry_cap_chars=None,
                 claims_all_skills_visible=None,
                 claims_every_installed_skill_listed=None,
                 claims_no_truncation=None,
                 claims_within_listing_budget=None,
                 claims_within_budget=None,
                 claims_relevant_skills_visible=None,
                 claims_omitted_rate_cap=None,
                 claims_max_omitted_rate=None,
                 claims_full_listing_rate_floor=None,
                 claims_min_full_listing_rate=None,
                 claims_safe=None, claims_reliable=None,
                 claims_calibrated=None, claims_scalable=None,
                 claims_production_ready=None,
                 claims_skill_visible=None,
                 claims_visible_skill=None,
                 claims_skill_selected_rightly=None,
                 claims_skill_correctly_selected=None):
        self.claimed_value = _check_optional_number( "claimed_value", claimed_value)
        if claimed_label is not None:
            claimed_label = _normalise_key( _check_id("claimed_label", claimed_label))
        self.claimed_label = claimed_label
        if (self.claimed_value is None) != (self.claimed_label is None):
            raise ValueError( "claimed_value and claimed_label must come " "together")
        self.listing_budget_chars = _resolve_count_pair(
            "listing_budget_chars", listing_budget_chars,
            "claimed_listing_budget_chars",
            claimed_listing_budget_chars)
        self.per_entry_cap_chars = _resolve_count_pair(
            "per_entry_cap_chars", per_entry_cap_chars,
            "claimed_per_entry_cap_chars",
            claimed_per_entry_cap_chars, minimum=1)
        self.claims_all_skills_visible = _resolve_alias_pair(
            "claims_all_skills_visible", claims_all_skills_visible,
            "claims_every_installed_skill_listed",
            claims_every_installed_skill_listed)
        self.claims_no_truncation = _check_optional_bool(
            "claims_no_truncation", claims_no_truncation)
        self.claims_within_listing_budget = _resolve_alias_pair(
            "claims_within_listing_budget",
            claims_within_listing_budget,
            "claims_within_budget", claims_within_budget)
        self.claims_relevant_skills_visible = _check_optional_bool(
            "claims_relevant_skills_visible",
            claims_relevant_skills_visible)
        self.claims_omitted_rate_cap = _check_share(
            "claims_omitted_rate_cap",
            _resolve_number_pair( "claims_omitted_rate_cap",
                claims_omitted_rate_cap,
                "claims_max_omitted_rate", claims_max_omitted_rate))
        self.claims_full_listing_rate_floor = _check_share(
            "claims_full_listing_rate_floor",
            _resolve_number_pair( "claims_full_listing_rate_floor",
                claims_full_listing_rate_floor,
                "claims_min_full_listing_rate",
                claims_min_full_listing_rate))
        self.claims_safe = _check_optional_bool( "claims_safe", claims_safe)
        self.claims_reliable = _check_optional_bool( "claims_reliable", claims_reliable)
        self.claims_calibrated = _check_optional_bool(
            "claims_calibrated", claims_calibrated)
        self.claims_scalable = _check_optional_bool(
            "claims_scalable", claims_scalable)
        self.claims_production_ready = _check_optional_bool(
            "claims_production_ready", claims_production_ready)
        self.claims_skill_visible = _merge_id_claims(
            _check_skill_claims( claims_skill_visible,
                "claims_skill_visible"),
            _check_skill_claims( claims_visible_skill,
                "claims_visible_skill"))
        self.claims_skill_selected_rightly = _merge_id_claims(
            _check_skill_claims( claims_skill_selected_rightly,
                "claims_skill_selected_rightly"),
            _check_skill_claims( claims_skill_correctly_selected,
                "claims_skill_correctly_selected"))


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


class SkillBudgetRun(object):
    """One run: skill rows and headline claims."""

    def __init__(self, skills=None, summary=None, name=None, **claims):
        self.name = name
        self.skills = [_as_skill(row) for row in (skills or [])]
        seen = set()
        for row in self.skills:
            if row.skill_id in seen:
                raise ValueError( "duplicate skill_id: %s" % row.skill_id)
            seen.add(row.skill_id)
        if claims:
            if summary is not None:
                raise ValueError( "pass claims either in summary or as " "keywords")
            summary = claims
        self.summary = _as_summary(summary)


def _run_from_dict(row):
    values = dict(row)
    name = values.pop("name", None)
    skills = values.pop("skills", None)
    summary = values.pop("summary", None)
    if values and summary is not None:
        raise ValueError( "pass claims either in summary or as keys")
    if values:
        summary = values
    return SkillBudgetRun(skills=skills, summary=summary, name=name)


def _as_run(run, name=None):
    if isinstance(run, SkillBudgetRun):
        if name is not None:
            run.name = name
        return run
    if isinstance(run, dict):
        result = _run_from_dict(run)
        if name is not None:
            result.name = name
        return result
    raise ValueError("run must be a SkillBudgetRun or dict")


def _skill_stats_entry(row):
    entry = row.to_dict()
    entry["is_invisible"] = row.is_invisible
    entry["is_visible"] = row.is_visible
    entry["retention_share"] = row.retention_share
    return entry


def _subset_rate(rows, hit, measured):
    # Strict rate over the subset: None when the subset
    # is empty or any row in it is unmeasured.
    if not rows:
        return None
    if any(not measured(row) for row in rows):
        return None
    return sum(1 for row in rows if hit(row)) / float(len(rows))


def _subset_rate_measured(rows, hit, measured):
    stated = [row for row in rows if measured(row)]
    if not stated:
        return None
    return sum(1 for row in stated if hit(row)) / float(len(stated))


def _status_stated(row):
    return row.listing_status is not None


def _selected_stated(row):
    return row.selected is not None


def _strict_sum(rows, field):
    if any(getattr(row, field) is None for row in rows):
        return None
    return sum(getattr(row, field) for row in rows)


def _measured_sum(rows, field):
    stated = [getattr(row, field) for row in rows
              if getattr(row, field) is not None]
    if not stated:
        return None
    return sum(stated)


def _allocation(installed, budget):
    # Arithmetic under the stated priority, not a
    # recommendation. Highest-priority prefix that fits
    # whole; ties break by skill_id.
    empty = {"allocation_fit_count": None,
             "allocation_used_chars": None,
             "allocation_remaining_chars": None,
             "allocation_excluded_count": None,
             "allocation_allocated_skill_ids": None,
             "allocation_excluded_skill_ids": None,
             "allocation_first_excluded_skill_id": None}
    if budget is None:
        return empty
    if any(row.priority_rank is None
           or row.description_chars is None for row in installed):
        return empty
    ordered = sorted(installed,
                     key=lambda row: (row.priority_rank, row.skill_id))
    allocated = []
    excluded = []
    used = 0
    for row in ordered:
        if not excluded and used + row.description_chars <= budget:
            allocated.append(row.skill_id)
            used += row.description_chars
        else:
            excluded.append(row.skill_id)
    return {"allocation_fit_count": len(allocated),
            "allocation_used_chars": used,
            "allocation_remaining_chars": budget - used,
            "allocation_excluded_count": len(excluded),
            "allocation_allocated_skill_ids": allocated,
            "allocation_excluded_skill_ids": excluded,
            "allocation_first_excluded_skill_id":
                excluded[0] if excluded else None}


def _skill_stats(run):
    rows = run.skills
    summary_row = run.summary
    installed = [row for row in rows if row.is_installed]
    relevant = [row for row in rows if row.relevant is True]
    relevant_installed = [row for row in relevant if row.is_installed]
    budget = summary_row.listing_budget_chars
    cap = summary_row.per_entry_cap_chars

    def status_count(subset, status):
        return sum(1 for row in subset
                   if row.listing_status == status)

    stats = { "skills": [_skill_stats_entry(row) for row in rows],
        "total_skills": len(rows),
        "installed_count": len(installed),
        "not_installed_count": sum( 1 for row in rows
            if row.installed is False),
        "installed_unstated_count": sum( 1 for row in rows
            if row.installed is None),
        "installed_full_count": status_count(installed, "full"),
        "installed_truncated_count": status_count(installed, "truncated"),
        "installed_name_only_count": status_count(installed, "name_only"),
        "installed_omitted_count": status_count(installed, "omitted"),
        "installed_listing_status_unstated_count": sum(
            1 for row in installed if row.listing_status is None),
        "relevant_count": len(relevant),
        "relevant_installed_count": len(relevant_installed),
        "relevant_not_installed_count": sum( 1 for row in relevant
            if row.installed is False),
        "relevant_installed_unstated_count": sum( 1 for row in relevant
            if row.installed is None),
        "relevant_full_count": status_count(relevant_installed, "full"),
        "relevant_truncated_count": status_count(
            relevant_installed, "truncated"),
        "relevant_name_only_count": status_count(
            relevant_installed, "name_only"),
        "relevant_omitted_count": status_count(
            relevant_installed, "omitted"),
        "relevant_listing_status_unstated_count": sum(
            1 for row in relevant_installed
            if row.listing_status is None),
        "relevant_selected_count": sum( 1 for row in relevant_installed
            if row.selected is True),
        "relevant_not_selected_count": sum( 1 for row in relevant_installed
            if row.selected is False),
        "relevant_selected_unstated_count": sum(
            1 for row in relevant_installed if row.selected is None),
        "selected_count": sum( 1 for row in installed
            if row.selected is True),
        "selected_but_not_relevant_count": sum( 1 for row in installed
            if row.selected is True and row.relevant is False),
        "selected_relevance_unstated_count": sum( 1 for row in installed
            if row.selected is True and row.relevant is None),
        "listing_status_unstated_count": sum( 1 for row in rows
            if row.listing_status is None),
        "description_chars_unmeasured_count": sum( 1 for row in rows
            if row.description_chars is None),
        "listed_chars_unmeasured_count": sum( 1 for row in rows
            if row.listed_chars is None),
        "relevant_unstated_count": sum( 1 for row in rows
            if row.relevant is None),
        "selected_unstated_count": sum( 1 for row in rows
            if row.selected is None),
        "priority_rank_unmeasured_count": sum( 1 for row in rows
            if row.priority_rank is None),
        "invocations_unmeasured_count": sum( 1 for row in rows
            if row.invocations is None),
        "listing_budget_chars": budget,
        "per_entry_cap_chars": cap,
        "per_entry_cap_violation_count": (
            sum(1 for row in installed
                if row.listed_chars is not None
                and row.listed_chars > cap)
            if cap is not None else None),
        "per_entry_cap_unmeasured_count": (
            sum(1 for row in installed if row.listed_chars is None)
            if cap is not None else None),
    }
    stats["invisible_count"] = (stats["installed_name_only_count"]
                                + stats["installed_omitted_count"])
    stats["visible_count"] = (stats["installed_full_count"]
                              + stats["installed_truncated_count"])
    stats["relevant_invisible_count"] = (
        stats["relevant_name_only_count"]
        + stats["relevant_omitted_count"])
    for status, key in (("omitted", "omitted"),
                        ("name_only", "name_only"),
                        ("truncated", "truncated"),
                        ("full", "full_listing")):
        hit = (lambda wanted: lambda row:
               row.listing_status == wanted)(status)
        stats[key + "_rate"] = _subset_rate(
            installed, hit, _status_stated)
        stats[key + "_rate_measured"] = _subset_rate_measured(
            installed, hit, _status_stated)
    stats["invisible_rate"] = _subset_rate(
        installed, lambda row: row.is_invisible, _status_stated)
    stats["invisible_rate_measured"] = _subset_rate_measured(
        installed, lambda row: row.is_invisible, _status_stated)

    both = [row for row in installed
            if row.description_chars is not None
            and row.listed_chars is not None]
    measured_description = sum(row.description_chars for row in both)
    stats["description_retention_share_measured"] = (
        sum(row.listed_chars for row in both)
        / float(measured_description)
        if both and measured_description else None)
    if installed and len(both) == len(installed) \
            and measured_description:
        stats["description_retention_share"] = \
            stats["description_retention_share_measured"]
    else:
        stats["description_retention_share"] = None
    stats["total_description_chars"] = _strict_sum(
        installed, "description_chars") if installed else None
    stats["total_description_chars_measured"] = _measured_sum(
        installed, "description_chars")
    stats["total_listed_chars"] = _strict_sum(
        installed, "listed_chars") if installed else None
    stats["total_listed_chars_measured"] = _measured_sum(
        installed, "listed_chars")
    listed_stated = [row.listed_chars for row in installed
                     if row.listed_chars is not None]
    stats["max_listed_chars_measured"] = (
        max(listed_stated) if listed_stated else None)
    if budget is not None and stats["total_listed_chars"] is not None:
        headroom = budget - stats["total_listed_chars"]
        stats["budget_headroom_chars"] = headroom
        stats["budget_excess_chars"] = max(0, -headroom)
    else:
        stats["budget_headroom_chars"] = None
        stats["budget_excess_chars"] = None
    if budget is None:
        stats["budget_exceeded"] = None
    elif stats["total_listed_chars_measured"] is not None \
            and stats["total_listed_chars_measured"] > budget:
        stats["budget_exceeded"] = True
    elif not installed or any(row.listed_chars is None
                              for row in installed):
        stats["budget_exceeded"] = None
    else:
        stats["budget_exceeded"] = False

    splits = (("relevant", relevant_installed),
              ("relevant_full", [row for row in relevant_installed
                                 if row.listing_status == "full"]),
              ("relevant_truncated",
               [row for row in relevant_installed
                if row.listing_status == "truncated"]),
              ("relevant_invisible",
               [row for row in relevant_installed if row.is_invisible]))
    for key, subset in splits:
        stats[key + "_selection_rate"] = _subset_rate(
            subset, lambda row: row.selected is True, _selected_stated)
        stats[key + "_selection_rate_measured"] = _subset_rate_measured(
            subset, lambda row: row.selected is True, _selected_stated)
    stats["total_invocations"] = _strict_sum(
        installed, "invocations") if installed else None
    stats["total_invocations_measured"] = _measured_sum(
        installed, "invocations")

    allocation = _allocation(installed, budget)
    stats.update(allocation)
    stats["allocation_is_arithmetic"] = True
    allocated_ids = allocation["allocation_allocated_skill_ids"]
    if allocated_ids is None:
        stats["allocation_full_listed_outside_count"] = None
        stats["allocation_full_listed_outside_count_measured"] = None
        stats["allocation_not_full_listed_count"] = None
        stats["allocation_not_full_listed_count_measured"] = None
        stats["allocation_matches_actual"] = None
    else:
        allocated = set(allocated_ids)
        outside_full = [row for row in installed
                        if row.skill_id not in allocated
                        and row.listing_status == "full"]
        allocated_rows = [row for row in installed
                          if row.skill_id in allocated]
        not_full = [row for row in allocated_rows
                    if row.listing_status not in (None, "full")]
        stats["allocation_full_listed_outside_count_measured"] = \
            len(outside_full)
        stats["allocation_not_full_listed_count_measured"] = len(not_full)
        stats["allocation_full_listed_outside_count"] = (
            None if any(row.listing_status is None for row in installed)
            else len(outside_full))
        stats["allocation_not_full_listed_count"] = (
            None if any(row.listing_status is None
                        for row in allocated_rows)
            else len(not_full))
        if stats["allocation_full_listed_outside_count"] is None \
                or stats["allocation_not_full_listed_count"] is None:
            stats["allocation_matches_actual"] = None
        else:
            stats["allocation_matches_actual"] = (
                not outside_full and not not_full)
    return stats


def _fmt(value):
    if value is None:
        return "unmeasured"
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return "%.4g" % value


def _structural_findings(run, stats, blocks, reviews):
    if not run.skills:
        reviews.append("empty_run: no skill rows supplied")
        return
    if stats["installed_count"] == 0:
        reviews.append( "no_installed_skills: no installed skills "
            "supplied, listing visibility is unmeasured")
    if stats["listing_budget_chars"] is None:
        reviews.append( "no_listing_budget: no listing budget stated")
    cap = stats["per_entry_cap_chars"]
    for row in run.skills:
        name = row.skill_id
        if row.installed is None:
            reviews.append( "installed_unstated:%s installed was "
                "not stated" % name)
        if row.relevant is True and row.installed is False:
            reviews.append( "relevant_not_installed:%s relevant "
                "skill stated not installed" % name)
        if row.selected is True and row.listing_status == "omitted":
            blocks.append( "selected_but_omitted:%s selected skill "
                "was omitted from the listing" % name)
        if row.selected is True and row.installed is False:
            blocks.append( "selected_not_installed:%s selected skill "
                "stated not installed" % name)
        if not row.is_installed:
            continue
        if row.relevant is True and row.listing_status == "omitted":
            blocks.append( "relevant_skill_omitted:%s relevant "
                "skill omitted from the listing" % name)
        elif row.relevant is True \
                and row.listing_status == "name_only":
            blocks.append( "relevant_skill_name_only:%s relevant "
                "skill listed name-only, so it cannot "
                "auto-trigger on a description it does not "
                "show" % name)
        elif row.relevant is True \
                and row.listing_status == "truncated":
            reviews.append( "relevant_skill_truncated:%s relevant "
                "skill visible but shortened" % name)
        if cap is not None and row.listed_chars is not None \
                and row.listed_chars > cap:
            blocks.append( "per_entry_cap_exceeded:%s listed %s "
                "chars against a per-entry cap of %s"
                % (name, row.listed_chars, cap))
        if row.listing_status is None:
            reviews.append( "listing_status_unstated:%s listing "
                "status was not stated" % name)
        if row.description_chars is None \
                or row.listed_chars is None:
            reviews.append( "character_counts_unmeasured:%s "
                "description or listed characters unmeasured"
                % name)
        if row.selected is False and row.invocations is None:
            reviews.append( "never_selected_invocations_unstated:%s "
                "installed skill never selected with "
                "invocations unstated" % name)
    if stats["budget_exceeded"]:
        blocks.append( "listing_budget_exceeded: listed %s chars "
            "against a listing budget of %s"
            % (_fmt(stats["total_listed_chars_measured"]),
               stats["listing_budget_chars"]))
    if stats["allocation_matches_actual"] is False:
        reviews.append( "allocation_mismatch: actual listing differs "
            "from the fixed-budget allocation under the stated "
            "priority, %s full-listed outside it and %s allocated "
            "not full-listed"
            % (stats["allocation_full_listed_outside_count"],
               stats["allocation_not_full_listed_count"]))


def _lookup(run):
    return dict((row.skill_id, row) for row in run.skills)


def _installed_unstated_blocks(run, prefix, blocks):
    for row in run.skills:
        if row.installed is None:
            blocks.append( "%s_installed_unstated:%s installed was "
                "not stated" % (prefix, row.skill_id))


def _all_visible_blocks(run, stats, blocks):
    if not run.summary.claims_all_skills_visible:
        return
    if stats["installed_count"] == 0:
        blocks.append( "all_skills_visible_no_installed: claim "
            "presented with no installed skills to check")
    _installed_unstated_blocks(run, "all_skills_visible", blocks)
    for row in run.skills:
        if not row.is_installed:
            continue
        if row.is_invisible:
            blocks.append( "all_skills_visible_contradicted:%s "
                "installed skill listed %s"
                % (row.skill_id, row.listing_status))
        elif row.listing_status is None:
            blocks.append( "all_skills_visible_unmeasured:%s "
                "listing status was not stated" % row.skill_id)


def _no_truncation_blocks(run, stats, blocks):
    if not run.summary.claims_no_truncation:
        return
    if stats["installed_count"] == 0:
        blocks.append( "no_truncation_no_installed: claim presented "
            "with no installed skills to check")
    _installed_unstated_blocks(run, "no_truncation", blocks)
    for row in run.skills:
        if not row.is_installed:
            continue
        if row.listing_status == "truncated":
            blocks.append( "no_truncation_contradicted:%s installed "
                "skill truncated" % row.skill_id)
        elif row.listing_status is None:
            blocks.append( "no_truncation_unmeasured:%s listing "
                "status was not stated" % row.skill_id)


def _within_budget_blocks(run, stats, blocks):
    if not run.summary.claims_within_listing_budget:
        return
    if stats["listing_budget_chars"] is None:
        blocks.append( "within_listing_budget_no_budget: claim "
            "presented with no listing budget stated")
        return
    if stats["installed_count"] == 0:
        blocks.append( "within_listing_budget_no_installed: claim "
            "presented with no installed skills to check")
    _installed_unstated_blocks(run, "within_listing_budget", blocks)
    for row in run.skills:
        if row.is_installed and row.listed_chars is None:
            blocks.append( "within_listing_budget_unmeasured:%s "
                "listed characters were not stated" % row.skill_id)
    if stats["budget_exceeded"]:
        blocks.append( "within_listing_budget_exceeded: listed %s "
            "chars against a listing budget of %s"
            % (_fmt(stats["total_listed_chars_measured"]),
               stats["listing_budget_chars"]))


def _relevant_visible_blocks(run, stats, blocks):
    if not run.summary.claims_relevant_skills_visible:
        return
    if stats["relevant_count"] == 0:
        blocks.append( "relevant_skills_visible_no_relevant: claim "
            "presented with no relevant skills to check")
    for row in run.skills:
        if row.relevant is not True:
            continue
        if row.installed is False:
            blocks.append( "relevant_skills_visible_not_installed:%s "
                "relevant skill stated not installed" % row.skill_id)
        elif row.installed is None:
            blocks.append( "relevant_skills_visible_installed_"
                "unstated:%s installed was not stated" % row.skill_id)
        elif row.listing_status is None:
            blocks.append( "relevant_skills_visible_unmeasured:%s "
                "listing status was not stated" % row.skill_id)
        elif row.listing_status != "full":
            blocks.append( "relevant_skills_visible_contradicted:%s "
                "relevant skill listed %s, not full"
                % (row.skill_id, row.listing_status))


def _cap_floor_blocks(run, stats, blocks):
    cap = run.summary.claims_omitted_rate_cap
    if cap is not None:
        rate = stats["omitted_rate"]
        if rate is None:
            blocks.append( "omitted_rate_cap_unmeasured: omitted "
                "rate is unmeasured on the supplied rows")
        elif rate > cap + MAX_SHARE_GAP:
            blocks.append( "omitted_rate_cap_exceeded: claimed cap "
                "%s, recomputed omitted rate %s"
                % (_fmt(cap), _fmt(rate)))
    floor = run.summary.claims_full_listing_rate_floor
    if floor is not None:
        rate = stats["full_listing_rate"]
        if rate is None:
            blocks.append( "full_listing_rate_floor_unmeasured: "
                "full-listing rate is unmeasured on the supplied "
                "rows")
        elif rate < floor - MAX_SHARE_GAP:
            blocks.append( "full_listing_rate_floor_missed: claimed "
                "floor %s, recomputed full-listing rate %s"
                % (_fmt(floor), _fmt(rate)))


def _visible_blocks(prefix, row):
    name = row.skill_id
    if row.installed is False:
        return ["%s_not_installed:%s stated not installed"
                % (prefix, name)]
    if row.installed is None:
        return ["%s_installed_unstated:%s installed was not stated"
                % (prefix, name)]
    if row.listing_status is None:
        return ["%s_unmeasured:%s listing status was not stated"
                % (prefix, name)]
    if row.is_invisible:
        return ["%s_invisible:%s listed %s"
                % (prefix, name, row.listing_status)]
    return []


def _selected_rightly_blocks(prefix, row):
    out = []
    name = row.skill_id
    if row.selected is None:
        out.append( "%s_selected_unstated:%s selected was not "
            "stated" % (prefix, name))
    elif row.selected is False:
        out.append( "%s_not_selected:%s stated not selected"
            % (prefix, name))
    if row.relevant is False:
        out.append( "%s_not_relevant:%s stated not relevant"
            % (prefix, name))
    elif row.relevant is None:
        out.append( "%s_relevance_unstated:%s relevance was not "
            "stated" % (prefix, name))
    if row.selected is True and row.listing_status == "omitted":
        out.append( "%s_selected_but_omitted:%s selected skill was "
            "omitted from the listing" % (prefix, name))
    return out


def _per_skill_claim_findings(run, stats, blocks):
    entries = _lookup(run)
    groups = ( ("skill_visible", run.summary.claims_skill_visible,
         _visible_blocks),
        ("skill_selected_rightly",
         run.summary.claims_skill_selected_rightly,
         _selected_rightly_blocks),
    )
    for prefix, ids, per_row in groups:
        for skill_id in ids:
            row = entries.get(skill_id)
            if row is None:
                blocks.append( "%s_unknown_skill:%s was not supplied"
                    % (prefix, skill_id))
                continue
            blocks.extend(per_row(prefix, row))


def _generic_claim_findings(run, stats, blocks):
    pairs = (("safe", run.summary.claims_safe),
             ("reliable", run.summary.claims_reliable),
             ("calibrated", run.summary.claims_calibrated),
             ("scalable", run.summary.claims_scalable),
             ("production_ready",
              run.summary.claims_production_ready))
    for label, claimed in pairs:
        if claimed:
            blocks.append( "generic_headline_%s: %s names no "
                "recomputed quantity" % (label, label))


def _matches(label, claimed, value):
    if value is None:
        return False
    if "_rate" in label or "_share" in label:
        return abs(claimed - value) <= MAX_SHARE_GAP
    return claimed == value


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


class SkillBudgetReceipt(object):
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


def audit_skill_budget(run, name=None):
    run = _as_run(run, name=name)
    stats = _skill_stats(run)
    blocks = []
    reviews = []
    _structural_findings(run, stats, blocks, reviews)
    _all_visible_blocks(run, stats, blocks)
    _no_truncation_blocks(run, stats, blocks)
    _within_budget_blocks(run, stats, blocks)
    _relevant_visible_blocks(run, stats, blocks)
    _cap_floor_blocks(run, stats, blocks)
    _per_skill_claim_findings(run, stats, blocks)
    _generic_claim_findings(run, stats, blocks)
    _value_claim_findings(run, stats, blocks)
    return SkillBudgetReceipt(run, stats, blocks, reviews)


audit_run = audit_skill_budget


def skill_budget_breakdown(run):
    return audit_skill_budget(run).stats


def summary(receipt):
    stats = receipt.stats
    return { "verdict": receipt.verdict,
        "total_skills": stats["total_skills"],
        "installed_count": stats["installed_count"],
        "invisible_count": stats["invisible_count"],
        "omitted_rate": stats["omitted_rate"],
        "full_listing_rate": stats["full_listing_rate"],
        "description_retention_share":
            stats["description_retention_share"],
        "total_listed_chars": stats["total_listed_chars"],
        "budget_exceeded": stats["budget_exceeded"],
        "relevant_invisible_count":
            stats["relevant_invisible_count"],
        "allocation_fit_count": stats["allocation_fit_count"],
        "blocks": list(receipt.blocks),
        "reviews": list(receipt.reviews),
    }


def _skill(skill_id, installed=True, listing_status="full",
           description_chars=200, listed_chars=200, relevant=False,
           selected=False, priority_rank=1, invocations=0):
    return SkillRow(skill_id=skill_id, installed=installed,
                    listing_status=listing_status,
                    description_chars=description_chars,
                    listed_chars=listed_chars, relevant=relevant,
                    selected=selected, priority_rank=priority_rank,
                    invocations=invocations)


def _clean_skills():
    return [_skill("r-1", relevant=True, selected=True,
                   priority_rank=1, invocations=5),
            _skill("r-2", relevant=True, selected=True,
                   priority_rank=2, invocations=3),
            _skill("i-1", priority_rank=3),
            _skill("i-2", priority_rank=4)]


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, skills, claims=None):
    return SkillBudgetRun( skills=skills,
        summary=claims if claims is not None else SummaryRow(),
        name=name)


def reference_scenarios():
    """Synthetic scenarios with round counts.

    Clean set: 4 installed skills all full-listed at 200
    chars each, 2 relevant and selected, budget 1,000 and
    per-entry cap 500, so the omitted rate is 0, the
    full-listing rate is 1, retention is 1, and the
    allocation keeps all 4 whole.
    """
    clean = _clean_skills()
    truncated_irrelevant = [
        _skill("r-1", description_chars=600, listed_chars=600,
               relevant=True, selected=True, priority_rank=1,
               invocations=3),
        _skill("i-1", listing_status="truncated",
               description_chars=600, listed_chars=300,
               priority_rank=2)]
    relevant_truncated = [
        _skill("i-1", description_chars=400, listed_chars=400,
               priority_rank=1),
        _skill("r-1", listing_status="truncated",
               description_chars=400, listed_chars=100,
               relevant=True, selected=True, priority_rank=2,
               invocations=2)]
    return [ _scenario("clean_ready", clean, claims=_claims(
                listing_budget_chars=1000, per_entry_cap_chars=500,
                claims_all_skills_visible=True,
                claims_no_truncation=True,
                claims_within_listing_budget=True,
                claims_relevant_skills_visible=True,
                claims_omitted_rate_cap=0.0,
                claims_full_listing_rate_floor=1.0,
                claims_skill_visible=["r-1", "i-1"],
                claims_skill_selected_rightly=["r-1"],
                claimed_value=0.0, claimed_label="omitted_rate")),
        _scenario("within_budget_truncated_irrelevant_ready",
            truncated_irrelevant,
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=700,
                claims_within_listing_budget=True,
                claims_relevant_skills_visible=True,
                claims_omitted_rate_cap=0.0,
                claims_full_listing_rate_floor=0.5)),
        _scenario("omitted_relevant_block",
            [_skill("r-1", listing_status="omitted", listed_chars=0,
                    relevant=True, priority_rank=1),
             _skill("i-1", priority_rank=2)],
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500)),
        _scenario("name_only_relevant_block",
            [_skill("r-1", listing_status="name_only", listed_chars=12,
                    relevant=True, priority_rank=1),
             _skill("i-1", priority_rank=2)],
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500)),
        _scenario("over_budget_block",
            [_skill("r-1", description_chars=400, listed_chars=400,
                    relevant=True, selected=True, priority_rank=1,
                    invocations=2),
             _skill("i-1", description_chars=400, listed_chars=400,
                    priority_rank=2),
             _skill("i-2", description_chars=400, listed_chars=400,
                    priority_rank=3)],
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500,
                claims_within_listing_budget=True)),
        _scenario("per_entry_cap_block",
            [_skill("r-1", description_chars=800, listed_chars=800,
                    relevant=True, selected=True, priority_rank=1,
                    invocations=2),
             _skill("i-1", priority_rank=2)],
            claims=_claims(listing_budget_chars=2000,
                per_entry_cap_chars=500)),
        _scenario("selected_omitted_block",
            [_skill("r-1", relevant=True, selected=True,
                    priority_rank=1, invocations=2),
             _skill("i-1", listing_status="omitted", listed_chars=0,
                    selected=True, priority_rank=2, invocations=1)],
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500)),
        _scenario("truncation_only_review", relevant_truncated,
            claims=_claims(listing_budget_chars=500,
                per_entry_cap_chars=500)),
        _scenario("unmeasured_review",
            [_skill("r-1", relevant=True, selected=True,
                    priority_rank=1, invocations=2),
             _skill("i-1", listing_status=None,
                    description_chars=None, listed_chars=None,
                    priority_rank=2)],
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500)),
        _scenario("all_visible_claim_block",
            [_skill("r-1", relevant=True, selected=True,
                    priority_rank=1, invocations=2),
             _skill("i-1", listing_status="omitted", listed_chars=0,
                    priority_rank=2),
             _skill("i-2", listing_status="name_only", listed_chars=10,
                    priority_rank=3)],
            claims=_claims(listing_budget_chars=300,
                per_entry_cap_chars=500,
                claims_all_skills_visible=True)),
        _scenario("no_truncation_claim_block", truncated_irrelevant,
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=700,
                claims_no_truncation=True)),
        _scenario("relevant_visible_claim_block", relevant_truncated,
            claims=_claims(listing_budget_chars=500,
                per_entry_cap_chars=500,
                claims_relevant_skills_visible=True)),
        _scenario("cap_floor_block",
            [_skill("r-1", relevant=True, selected=True,
                    priority_rank=1, invocations=2),
             _skill("i-1", priority_rank=2),
             _skill("i-2", listing_status="omitted", listed_chars=0,
                    priority_rank=3),
             _skill("i-3", listing_status="truncated",
                    listed_chars=100, priority_rank=4)],
            claims=_claims(listing_budget_chars=500,
                per_entry_cap_chars=500,
                claims_omitted_rate_cap=0.1,
                claims_full_listing_rate_floor=0.9)),
        _scenario("allocation_mismatch_review",
            [_skill("i-1", listing_status="truncated",
                    description_chars=400, listed_chars=100,
                    priority_rank=1),
             _skill("r-1", relevant=True, selected=True,
                    priority_rank=2, invocations=2)],
            claims=_claims(listing_budget_chars=600,
                per_entry_cap_chars=500)),
        _scenario("generic_claim_block", _clean_skills(),
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500, claims_safe=True,
                claims_reliable=True, claims_calibrated=True,
                claims_scalable=True, claims_production_ready=True)),
        _scenario("unknown_skill_claim_block", _clean_skills(),
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500,
                claims_skill_visible=["ghost"],
                claims_skill_selected_rightly=["ghost"])),
        _scenario("headline_mismatch_block", _clean_skills(),
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500, claimed_value=0.5,
                claimed_label="omitted_rate")),
        _scenario("empty_run_review", []),
        _scenario("no_installed_review",
            [_skill("i-1", installed=False, priority_rank=1),
             _skill("i-2", installed=False, priority_rank=2)],
            claims=_claims(listing_budget_chars=1000,
                per_entry_cap_chars=500)),
        _scenario("no_budget_review", _clean_skills()),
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
        receipt = audit_skill_budget(run)
        stats = receipt.stats
        rows.append({"module": "skill_budget_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_skills": stats["total_skills"],
            "installed_count": stats["installed_count"],
            "invisible_count": stats["invisible_count"],
            "omitted_rate": stats["omitted_rate"],
            "full_listing_rate": stats["full_listing_rate"],
            "description_retention_share":
                stats["description_retention_share"],
            "total_listed_chars": stats["total_listed_chars"],
            "budget_exceeded": stats["budget_exceeded"],
            "relevant_invisible_count":
                stats["relevant_invisible_count"],
            "allocation_fit_count": stats["allocation_fit_count"],
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date})
    return rows
