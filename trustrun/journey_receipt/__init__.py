"""Journey receipt.

Prior art, credited, not claimed. Contact
centers already measure containment (a
contact handled without a human handoff),
first-contact resolution, repeat-contact
rate, and customer satisfaction, and the
gap between containment and resolution is
already named in vendor and analyst
material. ContactBabel's December 2026
research (175 US centers, 1,000 consumers,
as summarized in the research log entry of
2026-12-29) reports AI versus human speed,
accuracy, first-contact resolution, and
satisfaction gaps and finds few centers
changed their metrics when they deployed
AI; those figures are ContactBabel's, not
this module's data, and no survey figure is
carried into the receipt arithmetic. Attify
already publishes a verified-resolution
standard (attify.app, Public Resolution
Standard v1.0, 2026-12-21, checked
2026-12-29): a claimed resolution counts as
audited only with no repeat contact within
a declared window (7 days in that standard,
with 24-hour, 3-day, and 14-day sensitivity
windows), no handoff, and a judge
confirmation, reported with claimed rate,
audited rate, and the gap. tau-bench and
tau2 (Sierra) already score grounded
database end-state and pass^k reliability
for tool-using agents. Resolution-over-
containment framing also appears in vendor
playbooks. Novelty here is partial, and
stated as such.

The unclaimed slice built here is an open,
deterministic auditor receipt over supplied
contact-history rows. It scrapes nothing,
reads no transcript, runs no judge, and
holds no platform integration. Rows are
supplied by the operator. The receipt
recomputes, from the rows alone:

- containment rate (contained contacts over
  eligible contacts) beside verified
  resolution, where verified means the
  contact was contained, was claimed
  resolved, and no same-customer, same-issue
  repeat contact starts inside a declared
  window after it, with the window fully
  observed;
- repeat-contact burden: repeat contacts,
  contacts per journey, journeys carrying a
  repeat, and contacts (and supplied effort
  minutes) per verified resolution;
- ranking inversion between agents or
  queues ranked by containment and the same
  agents ranked by verified resolution,
  pairwise and as a Kendall tau over the
  two rankings.

Every rate is recomputed from rows on a
named denominator. Containment, claimed
resolution, verified resolution over
eligible contacts, and verified resolution
over verifiable claimed contacts are four
different numbers answering four different
questions, and a headline carrying one of
them under another's label blocks by name
as label conflation. A claimed resolution
whose window is not yet fully observed is
censored: it is neither verified nor
failed, it leaves the verifiable
denominator, and a verified-resolution
headline signed over censored claims
blocks by name. Undefined quantities are
None, never zero and never guessed.

Definitions, stated plainly. Each row is
one contact: customer, issue key, agent or
queue, channel, start and optional end
timestamps, whether it was contained (no
human handoff), whether resolution was
claimed for it, optional customer
confirmation, and optional effort minutes.
A repeat of a contact is a later contact
from the same customer on the same issue
key starting after it and no later than the
declared window after it; a repeat exactly
at the window boundary counts, one after
the boundary does not. A journey is a
maximal chain of same-customer, same-issue
contacts where each step is inside the
window; a contact after a longer gap opens
a new journey. Repeat burden counts every
contact after the first in its journey.
Verified resolution here is a row-level
fact only: contained, claimed, and no
same-issue repeat inside the window. It
does not read the conversation and does
not judge whether the answer was right;
that semantic check is Attify's judge tier
and tau-bench's end-state check, credited
above and not duplicated here. A repeat on
a different issue does not fail
verification here, which is narrower than
Attify's any-repeat rule and is stated so
the two numbers are never compared as if
they were one.

Scope: a deterministic audit over supplied
rows. It judges the arithmetic, the
denominators, the censoring, the burden,
and the ranking, not whether containment
is good; a high but honestly reported
repeat burden is not a block, while a low
resolution headline built from the
containment number is. Thresholds are
auditor bars set here, not findings from
the credited work. The reference runs are
deterministic synthetic rows for invented
agents and customers, labelled synthetic.
They are not measurements of any contact
center, vendor, or product.
"""

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited work. Rates are fractions
# between 0 and 1 unless named pct.
# A claimed rate may differ from the measured
# one by rounding, not substance: half a
# percentage point.
MAX_CLAIM_GAP = 0.005
# Default declared window: 7 days, matching
# the window in the credited Attify standard
# so the two are comparable where their
# definitions overlap. Sensitivity windows
# are reported beside it, never substituted.
DEFAULT_WINDOW_DAYS = 7.0
SENSITIVITY_WINDOWS_DAYS = (1.0, 3.0, 7.0, 14.0)
# Rates over fewer contacts than this are
# unstable: at n=30 a rate near one half
# carries a Wilson half-width near eighteen
# points, so a headline on fewer cannot sign
# clean.
MIN_CONTACTS_FOR_STABLE_RATE = 30
# An agent or queue needs at least this many
# eligible contacts before its rates enter a
# ranking-inversion pair; below it the pair
# is named as unrankable, not ranked.
MIN_GROUP_FOR_RANKING = 10
# Masking: a group with at least this many
# contacts whose verified rate trails the
# pooled verified rate by this gap is being
# hidden by the pool.
MASKING_MIN_GROUP = 10
MASKING_GAP = 0.25
# Wilson interval z for a 95 percent band.
WILSON_Z = 1.96
# A Wilson half-width wider than this cannot
# sign a headline rate clean.
MAX_WILSON_HALF_WIDTH = 0.15
# Censored claimed resolutions above this
# share of claimed resolutions review even
# without a headline, because the verifiable
# denominator is then a selected subset.
MAX_CENSORED_SHARE = 0.20
# Containment minus verified resolution
# above this gap, with no claimed headline
# explaining it, reviews as a silent-failure
# pool: contained contacts that did not hold.
SILENT_FAILURE_GAP = 0.25

# Provenance values that describe a selected
# subset rather than all eligible contacts.
# A fleet-wide headline over one of these is
# selection wearing a population costume.
SELECTED_PROVENANCE = (
    "contained_only",
    "claimed_resolved_only",
    "surveyed_only",
    "escalated_only",
    "sampled_unweighted",
)

# Rate labels the receipt can sign, each with
# its denominator stated. A claimed dict may
# carry any of these keys; anything else is
# named as an unknown label.
RATE_DENOMINATORS = {
    "containment_rate":
        "contained contacts / eligible contacts",
    "claimed_resolution_rate":
        "claimed-resolved contacts / eligible "
        "contacts",
    "verified_resolution_rate":
        "verified contacts / eligible contacts "
        "with a fully observed window",
    "verified_of_claimed_rate":
        "verified contacts / claimed-resolved, "
        "contained contacts with a fully "
        "observed window",
    "repeat_contact_rate":
        "repeat contacts / eligible contacts",
    "handoff_rate":
        "handed-off contacts / eligible "
        "contacts",
    "customer_confirmed_rate":
        "customer-confirmed contacts / "
        "eligible contacts",
}

PRIOR_ART_REGISTRY = (
    {
        "name": "ContactBabel December 2026 "
                "contact-center research",
        "finding": "AI versus human speed, "
                   "accuracy, first-contact "
                   "resolution, and satisfaction "
                   "gaps; few centers changed "
                   "metrics on AI deployment",
        "caveats": "survey figures credited as "
                   "motivation only; no survey "
                   "number enters the receipt",
        "claimed_here": False,
    },
    {
        "name": "Attify Public Resolution "
                "Standard v1.0 (2026-12-21)",
        "finding": "claimed versus audited "
                   "resolution: no repeat "
                   "contact inside a declared "
                   "window, no handoff, judge "
                   "confirmation, window "
                   "sensitivity reporting",
        "caveats": "any-repeat rule plus a "
                   "judge tier; this receipt is "
                   "same-issue, row-level, and "
                   "judge-free, and adds burden "
                   "and ranking inversion",
        "claimed_here": False,
    },
    {
        "name": "tau-bench / tau2 (Sierra)",
        "finding": "grounded database end-state "
                   "scoring and pass^k "
                   "reliability for tool-using "
                   "agents",
        "caveats": "benchmark end-state, not an "
                   "auditor receipt over "
                   "supplied contact history",
        "claimed_here": False,
    },
    {
        "name": "Containment, deflection, "
                "first-contact resolution, and "
                "repeat-contact rate as "
                "contact-center metrics",
        "finding": "standard operational "
                   "definitions, including "
                   "containment counting "
                   "contacts that did not "
                   "escalate whether or not the "
                   "issue resolved",
        "caveats": "metric definitions credited; "
                   "the receipt recomputes them "
                   "from rows and audits the "
                   "labels put on them",
        "claimed_here": False,
    },
)


def _check_id(label, value):
    if not isinstance(value, str) or not value:
        raise ValueError(
            "%s must be a non-empty string" % label)
    return value


def _check_optional_id(label, value):
    if value is None:
        return None
    return _check_id(label, value)


def _check_number(label, value):
    if isinstance(value, bool) or not isinstance(
            value, (int, float)):
        raise ValueError(
            "%s must be a number" % label)
    if value != value or value in (
            float("inf"), float("-inf")):
        raise ValueError(
            "%s must be finite" % label)
    return float(value)


def _check_optional_number(label, value):
    if value is None:
        return None
    return _check_number(label, value)


def _check_rate(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0.0 or value > 1.0:
        raise ValueError(
            "%s must be between 0 and 1" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    return _check_bool(label, value)


def _parse_timestamp(label, value):
    """Parse an ISO date or datetime.

    A bare date is midnight at the start of
    that day. A trailing Z is read as UTC and
    dropped; offsets are kept only as wall
    time, because every comparison here is a
    difference inside one supplied history and
    mixing offsets silently would be worse
    than stating the rule. Rows that mix
    offset-aware and naive forms raise.
    """
    value = _check_id(label, value)
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(
            "%s must be an ISO date or datetime, "
            "got %r" % (label, value))
    return parsed


def _naive(moment):
    if moment.tzinfo is not None:
        return moment.replace(tzinfo=None)
    return moment


@dataclass
class ContactRow(object):
    """One supplied contact.

    contained means the contact ended without
    a human handoff. claimed_resolved means
    resolution was claimed for this contact by
    whoever supplied the row. The two are kept
    separate on purpose: a contained contact
    nobody claimed, and a claimed contact that
    was handed off, are both real shapes and
    the receipt names them instead of letting
    construction merge them.
    """

    contact_id: str
    customer_id: str
    issue_key: str
    agent: str
    started_at: str
    contained: bool
    claimed_resolved: bool
    channel: str = "chat"
    ended_at: object = None
    customer_confirmed: object = None
    effort_minutes: object = None

    def __post_init__(self):
        self.contact_id = _check_id(
            "contact_id", self.contact_id)
        self.customer_id = _check_id(
            "customer_id", self.customer_id)
        self.issue_key = _check_id(
            "issue_key", self.issue_key)
        self.agent = _check_id("agent", self.agent)
        self.channel = _check_id(
            "channel", self.channel)
        self.contained = _check_bool(
            "contained", self.contained)
        self.claimed_resolved = _check_bool(
            "claimed_resolved",
            self.claimed_resolved)
        self.customer_confirmed = (
            _check_optional_bool(
                "customer_confirmed",
                self.customer_confirmed))
        self.effort_minutes = (
            _check_optional_number(
                "effort_minutes",
                self.effort_minutes))
        if (self.effort_minutes is not None
                and self.effort_minutes < 0):
            raise ValueError(
                "effort_minutes must not be "
                "negative")
        self._started = _naive(_parse_timestamp(
            "started_at", self.started_at))
        if self.ended_at is None:
            self._ended = self._started
        else:
            self._ended = _naive(_parse_timestamp(
                "ended_at", self.ended_at))
            if self._ended < self._started:
                raise ValueError(
                    "ended_at must not precede "
                    "started_at for contact %s"
                    % self.contact_id)

    @property
    def started(self):
        return self._started

    @property
    def ended(self):
        return self._ended

    @property
    def handed_off(self):
        return not self.contained

    def to_dict(self):
        return {
            "contact_id": self.contact_id,
            "customer_id": self.customer_id,
            "issue_key": self.issue_key,
            "agent": self.agent,
            "channel": self.channel,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "contained": self.contained,
            "claimed_resolved":
                self.claimed_resolved,
            "customer_confirmed":
                self.customer_confirmed,
            "effort_minutes": self.effort_minutes,
        }


def _as_row(row):
    if isinstance(row, ContactRow):
        return row
    if isinstance(row, dict):
        return ContactRow(**row)
    raise ValueError(
        "contact row must be a ContactRow or a "
        "dict, got %r" % (row,))


@dataclass
class JourneyHistory(object):
    """A supplied contact history to audit.

    window_days is the declared repeat window.
    observation_end is when observation of the
    history stopped; a claimed resolution is
    verifiable only when observation_end is at
    least window_days after the contact. When
    observation_end is None it defaults to the
    latest contact end in the rows, which
    censors every claim inside the last window
    and is reported as such, never assumed
    away. claimed carries headline labels the
    operator asserts, checked against the
    recomputed rates. provenance states what
    population the rows came from.
    """

    name: str
    rows: list
    window_days: float = DEFAULT_WINDOW_DAYS
    observation_end: object = None
    claimed: dict = field(default_factory=dict)
    provenance: str = "all_contacts"
    synthetic: bool = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        if not isinstance(self.rows, (list, tuple)):
            raise ValueError("rows must be a list")
        self.rows = [_as_row(r) for r in self.rows]
        self.window_days = _check_number(
            "window_days", self.window_days)
        if self.window_days <= 0:
            raise ValueError(
                "window_days must be positive")
        if self.observation_end is not None:
            self._observation_end = _naive(
                _parse_timestamp(
                    "observation_end",
                    self.observation_end))
        elif self.rows:
            self._observation_end = max(
                r.ended for r in self.rows)
        else:
            self._observation_end = None
        if not isinstance(self.claimed, dict):
            raise ValueError(
                "claimed must be a dict")
        checked = {}
        for key, value in self.claimed.items():
            key = _check_id("claimed label", key)
            if key == "best_agent":
                checked[key] = _check_id(
                    "claimed best_agent", value)
            else:
                checked[key] = _check_rate(
                    "claimed %s" % key, value)
        self.claimed = checked
        self.provenance = _check_id(
            "provenance", self.provenance)
        self.synthetic = _check_bool(
            "synthetic", self.synthetic)

    @property
    def observation_end_moment(self):
        return self._observation_end


# Family-style alias, matching sibling modules.
JourneyReceiptRun = JourneyHistory


def _as_history(history):
    if isinstance(history, JourneyHistory):
        return history
    if isinstance(history, dict):
        return JourneyHistory(**history)
    raise ValueError(
        "history must be a JourneyHistory or a "
        "dict, got %r" % (history,))


def _ratio(numerator, denominator):
    if not denominator:
        return None
    return numerator / float(denominator)


def wilson_interval(successes, trials, z=WILSON_Z):
    """Wilson score interval for a proportion."""
    if trials <= 0:
        return {"low": None, "high": None,
                "half_width": None}
    p = successes / float(trials)
    denom = 1.0 + z * z / trials
    center = (p + z * z / (2.0 * trials)) / denom
    margin = (z * math.sqrt(
        p * (1.0 - p) / trials
        + z * z / (4.0 * trials * trials))
        / denom)
    low = max(0.0, center - margin)
    high = min(1.0, center + margin)
    return {"low": low, "high": high,
            "half_width": (high - low) / 2.0}


def quantile(values, q):
    """Linear-interpolation quantile, or None."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    pos = q * (len(ordered) - 1)
    low = int(math.floor(pos))
    high = int(math.ceil(pos))
    if low == high:
        return float(ordered[low])
    frac = pos - low
    return float(ordered[low] * (1.0 - frac)
                 + ordered[high] * frac)


def _mean(values):
    if not values:
        return None
    return sum(values) / float(len(values))


def _journeys(rows, window_days):
    """Group rows into journeys.

    A journey is a maximal chain of
    same-customer, same-issue contacts where
    each contact starts no later than
    window_days after the previous contact in
    the chain ended. Returns a list of lists
    of rows, each sorted by start, journeys
    ordered by first contact start then
    customer and issue, so output is
    deterministic for any input order.
    """
    window = timedelta(days=window_days)
    by_key = {}
    for row in rows:
        by_key.setdefault(
            (row.customer_id, row.issue_key),
            []).append(row)
    journeys = []
    for key in sorted(by_key):
        chain = sorted(
            by_key[key],
            key=lambda r: (r.started, r.contact_id))
        current = [chain[0]]
        for row in chain[1:]:
            previous = current[-1]
            if row.started - previous.ended <= window:
                current.append(row)
            else:
                journeys.append(current)
                current = [row]
        journeys.append(current)
    journeys.sort(key=lambda j: (
        j[0].started, j[0].customer_id,
        j[0].issue_key, j[0].contact_id))
    return journeys


def _repeat_ids(rows, window_days):
    """Contact ids that repeat a prior contact.

    A contact repeats when an earlier
    same-customer, same-issue contact ended
    inside the window before it started.
    Chain membership gives the same set: every
    journey member after the first.
    """
    repeats = set()
    for journey in _journeys(rows, window_days):
        for row in journey[1:]:
            repeats.add(row.contact_id)
    return repeats


def _has_repeat_after(row, rows_by_key,
                      window_days):
    """True when a same-issue repeat follows.

    The repeat must start strictly after this
    contact ended and no later than
    window_days after it ended. A repeat
    starting exactly at the boundary counts.
    """
    window = timedelta(days=window_days)
    for other in rows_by_key.get(
            (row.customer_id, row.issue_key), ()):
        if other.contact_id == row.contact_id:
            continue
        delta = other.started - row.ended
        if timedelta(0) < delta <= window:
            return True
    return False


def _window_observed(history, row, window_days):
    """True when the full window was observed."""
    end = history.observation_end_moment
    if end is None:
        return False
    return end >= row.ended + timedelta(
        days=window_days)


def _group_stats(rows, history, window_days):
    """Recomputed rates for one set of rows.

    Repeat and verification look at the whole
    history, not only the group, because a
    repeat handled by another agent still
    fails the first contact's verification.
    Denominators are named in every key's
    companion count.
    """
    all_rows = history.rows
    by_key = {}
    for row in all_rows:
        by_key.setdefault(
            (row.customer_id, row.issue_key),
            []).append(row)
    repeats = _repeat_ids(all_rows, window_days)
    eligible = len(rows)
    contained = sum(1 for r in rows if r.contained)
    claimed = sum(
        1 for r in rows if r.claimed_resolved)
    claimed_contained = [
        r for r in rows
        if r.claimed_resolved and r.contained]
    verifiable = [
        r for r in claimed_contained
        if _window_observed(history, r, window_days)]
    censored = [
        r for r in claimed_contained
        if not _window_observed(
            history, r, window_days)]
    verified = [
        r for r in verifiable
        if not _has_repeat_after(
            r, by_key, window_days)]
    failed = [
        r for r in verifiable
        if _has_repeat_after(r, by_key, window_days)]
    observed_eligible = [
        r for r in rows
        if _window_observed(history, r, window_days)]
    repeat_count = sum(
        1 for r in rows
        if r.contact_id in repeats)
    confirmed = sum(
        1 for r in rows if r.customer_confirmed)
    effort = [r.effort_minutes for r in rows
              if r.effort_minutes is not None]
    stats = {
        "eligible_contacts": eligible,
        "contained_contacts": contained,
        "containment_rate":
            _ratio(contained, eligible),
        "containment_wilson_95":
            wilson_interval(contained, eligible),
        "handed_off_contacts": eligible - contained,
        "handoff_rate":
            _ratio(eligible - contained, eligible),
        "claimed_resolved_contacts": claimed,
        "claimed_resolution_rate":
            _ratio(claimed, eligible),
        "claimed_contained_contacts":
            len(claimed_contained),
        "claimed_but_handed_off_contacts": sum(
            1 for r in rows
            if r.claimed_resolved
            and not r.contained),
        "contained_not_claimed_contacts": sum(
            1 for r in rows
            if r.contained
            and not r.claimed_resolved),
        "verifiable_claimed_contacts":
            len(verifiable),
        "censored_claimed_contacts": len(censored),
        "verified_contacts": len(verified),
        "failed_verification_contacts":
            len(failed),
        "observed_window_contacts":
            len(observed_eligible),
        "verified_resolution_rate":
            _ratio(len(verified),
                   len(observed_eligible)),
        "verified_wilson_95": wilson_interval(
            len(verified), len(observed_eligible)),
        "verified_of_claimed_rate":
            _ratio(len(verified), len(verifiable)),
        "repeat_contacts": repeat_count,
        "repeat_contact_rate":
            _ratio(repeat_count, eligible),
        "customer_confirmed_contacts": confirmed,
        "customer_confirmed_rate":
            _ratio(confirmed, eligible),
        "effort_minutes_total":
            sum(effort) if effort else None,
        "effort_minutes_known_contacts":
            len(effort),
    }
    return stats


def _burden(history, window_days, pooled):
    """Repeat-contact burden over the history."""
    journeys = _journeys(history.rows, window_days)
    sizes = [len(j) for j in journeys]
    with_repeat = sum(1 for s in sizes if s > 1)
    verified = pooled["verified_contacts"]
    eligible = pooled["eligible_contacts"]
    effort_total = pooled["effort_minutes_total"]
    return {
        "journeys": len(journeys),
        "journeys_with_repeat": with_repeat,
        "journeys_with_repeat_share":
            _ratio(with_repeat, len(journeys)),
        "contacts_per_journey": _mean(sizes),
        "median_contacts_per_journey":
            quantile(sizes, 0.5),
        "p90_contacts_per_journey":
            quantile(sizes, 0.9),
        "max_contacts_per_journey":
            max(sizes) if sizes else None,
        "repeat_contacts": pooled["repeat_contacts"],
        "repeat_contact_rate":
            pooled["repeat_contact_rate"],
        "extra_contacts_per_verified_resolution":
            _ratio(pooled["repeat_contacts"],
                   verified),
        "contacts_per_verified_resolution":
            _ratio(eligible, verified),
        "effort_minutes_per_verified_resolution":
            (None if effort_total is None
             or not verified
             else effort_total / float(verified)),
    }


def _breakdown(history, window_days, key):
    groups = {}
    for row in history.rows:
        groups.setdefault(key(row), []).append(row)
    return {
        name: _group_stats(rows, history, window_days)
        for name, rows in sorted(groups.items())
    }


def _rankings(by_agent):
    """Containment versus verified rankings.

    Only agents with at least
    MIN_GROUP_FOR_RANKING eligible contacts
    and a defined verified rate are ranked.
    An inversion is a pair whose strict order
    flips between the two rankings. Kendall
    tau counts concordant minus discordant
    pairs over all strict pairs; ties on
    either side are named, not ranked.
    """
    rankable = {
        name: stats for name, stats
        in by_agent.items()
        if stats["eligible_contacts"]
        >= MIN_GROUP_FOR_RANKING
        and stats["verified_resolution_rate"]
        is not None
        and stats["containment_rate"] is not None}
    unrankable = sorted(
        set(by_agent) - set(rankable))
    by_containment = sorted(
        rankable,
        key=lambda n: (
            -rankable[n]["containment_rate"], n))
    by_verified = sorted(
        rankable,
        key=lambda n: (
            -rankable[n]["verified_resolution_rate"],
            n))
    inversions = []
    concordant = 0
    discordant = 0
    tied = 0
    names = sorted(rankable)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            dc = (rankable[a]["containment_rate"]
                  - rankable[b]["containment_rate"])
            dv = (rankable[a][
                      "verified_resolution_rate"]
                  - rankable[b][
                      "verified_resolution_rate"])
            if dc == 0 or dv == 0:
                tied += 1
                continue
            if (dc > 0) == (dv > 0):
                concordant += 1
            else:
                discordant += 1
                higher_containment = a if dc > 0 else b
                higher_verified = a if dv > 0 else b
                inversions.append({
                    "pair": [a, b],
                    "higher_by_containment":
                        higher_containment,
                    "higher_by_verified_resolution":
                        higher_verified,
                    "containment_rates": {
                        a: rankable[a][
                            "containment_rate"],
                        b: rankable[b][
                            "containment_rate"]},
                    "verified_resolution_rates": {
                        a: rankable[a][
                            "verified_resolution_rate"],
                        b: rankable[b][
                            "verified_resolution_rate"]},
                })
    strict_pairs = concordant + discordant
    return {
        "rankable_agents": names,
        "unrankable_agents": unrankable,
        "by_containment": by_containment,
        "by_verified_resolution": by_verified,
        "inversions": inversions,
        "inversion_count": len(inversions),
        "concordant_pairs": concordant,
        "discordant_pairs": discordant,
        "tied_pairs": tied,
        "kendall_tau": (
            None if not strict_pairs else
            (concordant - discordant)
            / float(strict_pairs)),
        "best_by_containment":
            by_containment[0] if by_containment
            else None,
        "best_by_verified_resolution":
            by_verified[0] if by_verified else None,
    }


def _sensitivity(history):
    """Verified rates at sensitivity windows.

    The declared window signs the receipt;
    these rows only show how much the choice
    of window moves the number.
    """
    out = {}
    for days in SENSITIVITY_WINDOWS_DAYS:
        stats = _group_stats(
            history.rows, history, days)
        out["%g" % days] = {
            "window_days": days,
            "verified_contacts":
                stats["verified_contacts"],
            "verified_resolution_rate":
                stats["verified_resolution_rate"],
            "verified_of_claimed_rate":
                stats["verified_of_claimed_rate"],
            "censored_claimed_contacts":
                stats["censored_claimed_contacts"],
            "repeat_contacts":
                stats["repeat_contacts"],
        }
    return out


def _stats(history):
    window = history.window_days
    pooled = _group_stats(
        history.rows, history, window)
    by_agent = _breakdown(
        history, window, lambda r: r.agent)
    return {
        "window_days": window,
        "observation_end": (
            None if history.observation_end_moment
            is None else
            history.observation_end_moment
            .isoformat()),
        "observation_end_supplied":
            history.observation_end is not None,
        "provenance": history.provenance,
        "pooled": pooled,
        "burden": _burden(history, window, pooled),
        "by_agent": by_agent,
        "by_channel": _breakdown(
            history, window, lambda r: r.channel),
        "by_issue": _breakdown(
            history, window, lambda r: r.issue_key),
        "rankings": _rankings(by_agent),
        "window_sensitivity": _sensitivity(history),
        "rate_denominators":
            dict(RATE_DENOMINATORS),
    }


def _findings(history, stats, blocks, reviews):
    pooled = stats["pooled"]
    eligible = pooled["eligible_contacts"]
    if eligible == 0:
        reviews.append(
            "no eligible contacts supplied: every "
            "rate is undefined (None), and no "
            "headline can be signed over an empty "
            "history")
        return
    seen = {}
    duplicates = []
    for row in history.rows:
        if row.contact_id in seen:
            duplicates.append(row.contact_id)
        seen[row.contact_id] = row
    if duplicates:
        blocks.append(
            "duplicate contact_id values %s: the "
            "same contact counted twice moves "
            "every denominator"
            % sorted(set(duplicates)))
    if history.provenance in SELECTED_PROVENANCE:
        message = (
            "provenance %r is a selected subset, "
            "not all eligible contacts: rates "
            "recomputed here describe the subset "
            "only" % history.provenance)
        if history.claimed:
            blocks.append(
                message + "; a headline claim over "
                "a selected subset cannot sign as "
                "a population rate")
        else:
            reviews.append(message)
    if not stats["observation_end_supplied"]:
        reviews.append(
            "observation_end not supplied: it "
            "defaults to the latest contact end "
            "(%s), so every claimed resolution "
            "inside the last %g days is censored "
            "rather than verified"
            % (stats["observation_end"],
               stats["window_days"]))
    censored = pooled["censored_claimed_contacts"]
    claimed_contained = pooled[
        "claimed_contained_contacts"]
    if censored:
        share = _ratio(censored, claimed_contained)
        if "verified_resolution_rate" in history.claimed \
                or "verified_of_claimed_rate" \
                in history.claimed:
            blocks.append(
                "%d of %d claimed, contained "
                "contacts are censored (window not "
                "fully observed): a verified-"
                "resolution headline signed now "
                "rests on a denominator that "
                "excludes them silently"
                % (censored, claimed_contained))
        elif share is not None \
                and share > MAX_CENSORED_SHARE:
            reviews.append(
                "%d of %d claimed, contained "
                "contacts (%.3f) are censored: the "
                "verifiable denominator is a "
                "selected subset until observation "
                "catches up"
                % (censored, claimed_contained, share))
    handed = pooled["claimed_but_handed_off_contacts"]
    if handed:
        message = (
            "%d contacts are claimed resolved but "
            "were handed off: claimed resolution "
            "that needed a human is not contained "
            "resolution, and none of them can "
            "verify here" % handed)
        if "claimed_resolution_rate" in history.claimed \
                or "verified_resolution_rate" \
                in history.claimed:
            blocks.append(message)
        else:
            reviews.append(message)
    if eligible < MIN_CONTACTS_FOR_STABLE_RATE:
        reviews.append(
            "only %d eligible contacts: rates over "
            "fewer than %d contacts are unstable "
            "and cannot sign clean"
            % (eligible, MIN_CONTACTS_FOR_STABLE_RATE))
    for label, interval in (
            ("containment",
             pooled["containment_wilson_95"]),
            ("verified resolution",
             pooled["verified_wilson_95"])):
        half = interval["half_width"]
        if half is not None \
                and half > MAX_WILSON_HALF_WIDTH:
            reviews.append(
                "%s Wilson 95 half-width %.3f is "
                "wider than the %.3f bar: the "
                "headline rate is not pinned down "
                "by this many contacts"
                % (label, half, MAX_WILSON_HALF_WIDTH))
    containment = pooled["containment_rate"]
    verified = pooled["verified_resolution_rate"]
    if containment is not None \
            and verified is not None \
            and containment - verified \
            > SILENT_FAILURE_GAP \
            and not history.claimed:
        reviews.append(
            "containment %.3f minus verified "
            "resolution %.3f leaves a %.3f "
            "silent-failure pool: contained "
            "contacts whose issue came back "
            "inside the window, or was never "
            "claimed resolved"
            % (containment, verified,
               containment - verified))
    rankings = stats["rankings"]
    if rankings["inversions"]:
        pairs = "; ".join(
            "%s beats %s on containment but "
            "trails on verified resolution"
            % (inv["higher_by_containment"],
               inv["higher_by_verified_resolution"])
            for inv in rankings["inversions"])
        message = (
            "ranking inversion: %s (Kendall tau "
            "%.3f over %d strict pair(s))"
            % (pairs, rankings["kendall_tau"],
               rankings["concordant_pairs"]
               + rankings["discordant_pairs"]))
        best_claimed = history.claimed.get("best_agent")
        if best_claimed is not None and best_claimed \
                == rankings["best_by_containment"] \
                and best_claimed != rankings[
                    "best_by_verified_resolution"]:
            blocks.append(
                message + "; the claimed best agent "
                "%r is best by containment only, "
                "not by verified resolution"
                % best_claimed)
        else:
            reviews.append(message)
    if rankings["unrankable_agents"] \
            and len(stats["by_agent"]) > 1:
        reviews.append(
            "agents %s are unrankable (fewer than "
            "%d eligible contacts or no observed "
            "window): they are named here, not "
            "silently dropped from the ranking"
            % (rankings["unrankable_agents"],
               MIN_GROUP_FOR_RANKING))
    for dimension in ("by_agent", "by_channel",
                      "by_issue"):
        for name, group in sorted(
                stats[dimension].items()):
            rate = group["verified_resolution_rate"]
            if rate is None or verified is None:
                continue
            if group["eligible_contacts"] \
                    >= MASKING_MIN_GROUP \
                    and verified - rate > MASKING_GAP:
                reviews.append(
                    "masking: %s %r verifies at "
                    "%.3f over %d contacts, %.3f "
                    "under the pooled %.3f: the "
                    "pool hides this group"
                    % (dimension[3:], name, rate,
                       group["eligible_contacts"],
                       verified - rate, verified))


def _claim_checks(history, stats, blocks, reviews):
    pooled = stats["pooled"]
    measured = {
        label: pooled[label]
        for label in RATE_DENOMINATORS}
    for label, claimed_value in sorted(
            history.claimed.items()):
        if label == "best_agent":
            rankings = stats["rankings"]
            best_verified = rankings[
                "best_by_verified_resolution"]
            if best_verified is None:
                blocks.append(
                    "claimed best_agent %r cannot "
                    "be checked: no agent is "
                    "rankable by verified "
                    "resolution" % claimed_value)
            elif claimed_value != best_verified \
                    and claimed_value != rankings[
                        "best_by_containment"]:
                blocks.append(
                    "claimed best_agent %r is best "
                    "by neither containment (%r) "
                    "nor verified resolution (%r)"
                    % (claimed_value,
                       rankings["best_by_containment"],
                       best_verified))
            continue
        if label not in RATE_DENOMINATORS:
            blocks.append(
                "claimed label %r is not a rate "
                "this receipt can sign; signable "
                "labels are %s"
                % (label, sorted(RATE_DENOMINATORS)))
            continue
        actual = measured[label]
        if actual is None:
            blocks.append(
                "claimed %s %.3f cannot be signed: "
                "the recomputed rate is undefined "
                "(empty denominator: %s)"
                % (label, claimed_value,
                   RATE_DENOMINATORS[label]))
            continue
        if abs(claimed_value - actual) \
                <= MAX_CLAIM_GAP:
            continue
        conflated = None
        for other, other_value in measured.items():
            if other == label or other_value is None:
                continue
            if abs(claimed_value - other_value) \
                    <= MAX_CLAIM_GAP:
                conflated = other
                break
        if conflated is not None:
            blocks.append(
                "label conflation: claimed %s "
                "%.3f is the recomputed %s "
                "(%s), not the recomputed %s "
                "%.3f (%s); one denominator is "
                "wearing another label"
                % (label, claimed_value, conflated,
                   RATE_DENOMINATORS[conflated],
                   label, actual,
                   RATE_DENOMINATORS[label]))
        else:
            blocks.append(
                "claimed %s %.3f does not match "
                "the recomputed %.3f (%s) within "
                "the %.3f rounding bar"
                % (label, claimed_value, actual,
                   RATE_DENOMINATORS[label],
                   MAX_CLAIM_GAP))


@dataclass
class JourneyReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK.
    blocks and reviews are named findings:
    plain strings carrying the counts and
    denominators behind them, so a reader can
    re-check every line against the supplied
    history. stats carries every recomputed
    quantity with its denominator.
    """

    name: str
    verdict: str
    synthetic: bool
    claimed: dict
    stats: dict
    blocks: list = field(default_factory=list)
    reviews: list = field(default_factory=list)

    def to_dict(self):
        return {
            "name": self.name,
            "verdict": self.verdict,
            "synthetic": self.synthetic,
            "claimed": dict(self.claimed),
            "stats": self.stats,
            "blocks": list(self.blocks),
            "reviews": list(self.reviews),
            "prior_art": [
                dict(entry)
                for entry in PRIOR_ART_REGISTRY],
        }

    def __getitem__(self, key):
        return self.to_dict()[key]


def audit_journey_history(history):
    """Audit one supplied history, return receipt.

    Verdict is BLOCK when any block fires,
    else REVIEW when any review fires, else
    READY.
    """
    history = _as_history(history)
    stats = _stats(history)
    blocks = []
    reviews = []
    _findings(history, stats, blocks, reviews)
    _claim_checks(history, stats, blocks, reviews)
    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    return JourneyReceipt(
        name=history.name,
        verdict=verdict,
        synthetic=history.synthetic,
        claimed=dict(history.claimed),
        stats=stats,
        blocks=blocks,
        reviews=reviews)


# Family-style alias: audit_run(history).
audit_run = audit_journey_history


def agent_breakdown(history):
    """Per-agent recomputed rates."""
    history = _as_history(history)
    return _stats(history)["by_agent"]


def rank_agents(history):
    """Containment versus verified rankings."""
    history = _as_history(history)
    return _stats(history)["rankings"]


def compare_histories(histories, baseline=None):
    """Delta histories against a baseline.

    Deltas are withheld where the declared
    window or provenance differs: verified
    resolution at a 7-day window minus
    verified resolution at a 3-day window is
    a definition change wearing a trend
    costume.
    """
    histories = [_as_history(h) for h in histories]
    if not histories:
        return []
    base = (_as_history(baseline)
            if baseline is not None else histories[0])
    base_receipt = audit_journey_history(base)
    out = []
    for history in histories:
        receipt = audit_journey_history(history)
        comparable = (
            history.window_days == base.window_days
            and history.provenance
            == base.provenance)
        entry = {
            "name": history.name,
            "verdict": receipt.verdict,
            "baseline": base.name,
            "comparable": comparable,
            "deltas": None,
            "refusal": None,
        }
        if comparable:
            deltas = {}
            for key in (
                    "containment_rate",
                    "claimed_resolution_rate",
                    "verified_resolution_rate",
                    "verified_of_claimed_rate",
                    "repeat_contact_rate"):
                mine = receipt.stats["pooled"][key]
                theirs = base_receipt.stats[
                    "pooled"][key]
                deltas[key] = (
                    None if mine is None
                    or theirs is None
                    else mine - theirs)
            entry["deltas"] = deltas
        else:
            entry["refusal"] = (
                "cross-basis comparison refused: "
                "window %g days and provenance %r "
                "do not match baseline window %g "
                "days and provenance %r"
                % (history.window_days,
                   history.provenance,
                   base.window_days,
                   base.provenance))
        out.append(entry)
    return out


def _synthetic_rows(prefix, agent, journeys,
                    repeat_journeys, contained_count,
                    claimed_count, issue="billing",
                    channel="chat", effort_minutes=6.0):
    """Deterministic synthetic contact rows.

    The first repeat_journeys journeys carry
    one repeat contact two days after the
    first. Contained and claimed flags are
    assigned to the first contained_count and
    claimed_count contacts in row order, so
    every count in a reference arm is exact
    by construction and re-checkable by hand.
    """
    rows = []
    position = 0
    base = datetime(2026, 1, 1)
    for journey in range(journeys):
        contacts = 2 if journey < repeat_journeys \
            else 1
        for step in range(contacts):
            started = base + timedelta(
                days=(journey % 10) + 2 * step)
            rows.append(ContactRow(
                contact_id="%s-%03d" % (prefix,
                                        position),
                customer_id="%s-cust-%03d"
                            % (prefix, journey),
                issue_key=issue,
                agent=agent,
                channel=channel,
                started_at=started.date().isoformat(),
                contained=position < contained_count,
                claimed_resolved=(
                    position < claimed_count),
                effort_minutes=effort_minutes))
            position += 1
    return rows


def _synthetic_history(name, specs, claimed=None,
                       provenance="all_contacts",
                       observation_end="2026-03-01",
                       window_days=DEFAULT_WINDOW_DAYS):
    rows = []
    for spec in specs:
        rows.extend(_synthetic_rows(**spec))
    return JourneyHistory(
        name=name, rows=rows,
        window_days=window_days,
        observation_end=observation_end,
        claimed=claimed or {},
        provenance=provenance, synthetic=True)


def reference_runs():
    """Synthetic reference arms, invented agents.

    Counts are exact by construction; the
    tests pin the verdict and the headline
    numbers of every arm.
    """
    clean_spec = {
        "prefix": "clean", "agent": "Aurora",
        "journeys": 60, "repeat_journeys": 3,
        "contained_count": 57, "claimed_count": 54}
    fast_spec = {
        "prefix": "fast", "agent": "Fast",
        "journeys": 50, "repeat_journeys": 25,
        "contained_count": 72, "claimed_count": 72}
    steady_spec = {
        "prefix": "steady", "agent": "Steady",
        "journeys": 50, "repeat_journeys": 2,
        "contained_count": 42, "claimed_count": 42}
    duplicate_rows = _synthetic_rows(**clean_spec)
    duplicate_rows.append(ContactRow(
        contact_id=duplicate_rows[0].contact_id,
        customer_id="dup-cust-001",
        issue_key="billing", agent="Aurora",
        started_at="2026-01-20", contained=True,
        claimed_resolved=True, effort_minutes=6.0))
    return [
        _synthetic_history(
            "clean_resolution", [clean_spec],
            claimed={
                "containment_rate": 0.905,
                "verified_resolution_rate": 0.810}),
        _synthetic_history(
            "containment_as_resolution",
            [{"prefix": "infl", "agent": "Aurora",
              "journeys": 60, "repeat_journeys": 30,
              "contained_count": 81,
              "claimed_count": 81}],
            claimed={"verified_resolution_rate": 0.90}),
        _synthetic_history(
            "ranking_inversion_claimed_best",
            [fast_spec, steady_spec],
            claimed={"best_agent": "Fast"}),
        _synthetic_history(
            "ranking_inversion_unclaimed",
            [fast_spec, steady_spec]),
        _synthetic_history(
            "censored_headline", [clean_spec],
            claimed={"verified_resolution_rate": 0.810},
            observation_end="2026-01-05"),
        _synthetic_history(
            "small_history",
            [{"prefix": "small", "agent": "Aurora",
              "journeys": 12, "repeat_journeys": 0,
              "contained_count": 11,
              "claimed_count": 10}]),
        _synthetic_history(
            "claimed_but_handed_off",
            [{"prefix": "hand", "agent": "Aurora",
              "journeys": 60, "repeat_journeys": 0,
              "contained_count": 40,
              "claimed_count": 50}],
            claimed={
                "claimed_resolution_rate": 0.833}),
        _synthetic_history(
            "contained_only_provenance",
            [clean_spec],
            claimed={"containment_rate": 0.905},
            provenance="contained_only"),
        _synthetic_history(
            "masking_by_issue",
            [{"prefix": "bill", "agent": "Aurora",
              "journeys": 150, "repeat_journeys": 0,
              "contained_count": 147,
              "claimed_count": 144,
              "issue": "billing"},
             {"prefix": "ship", "agent": "Aurora",
              "journeys": 50, "repeat_journeys": 40,
              "contained_count": 85,
              "claimed_count": 83,
              "issue": "shipping"}]),
        _synthetic_history(
            "honest_high_burden",
            [{"prefix": "burd", "agent": "Aurora",
              "journeys": 40, "repeat_journeys": 35,
              "contained_count": 70,
              "claimed_count": 68}],
            claimed={
                "containment_rate": 0.933,
                "verified_resolution_rate": 0.453,
                "repeat_contact_rate": 0.467}),
        _synthetic_history(
            "two_agents_aligned",
            [{"prefix": "al-a", "agent": "Aurora",
              "journeys": 50, "repeat_journeys": 2,
              "contained_count": 48,
              "claimed_count": 46},
             {"prefix": "al-b", "agent": "Boreal",
              "journeys": 50, "repeat_journeys": 5,
              "contained_count": 42,
              "claimed_count": 40}]),
        JourneyHistory(
            name="empty_history", rows=[],
            synthetic=True),
        JourneyHistory(
            name="duplicate_contact_id",
            rows=duplicate_rows,
            observation_end="2026-03-01",
            synthetic=True),
    ]


def labeled_rows(date="2026-12-29"):
    """Labeled rows from actually running audits.

    One row per reference arm, carrying the
    verdict and the key measured numbers the
    receipt computed. Synthetic throughout.
    """
    rows = []
    for history in reference_runs():
        receipt = audit_journey_history(history)
        pooled = receipt.stats["pooled"]
        burden = receipt.stats["burden"]
        rankings = receipt.stats["rankings"]
        rows.append({
            "module": "journey_receipt",
            "arm": history.name,
            "synthetic": True,
            "verdict": receipt.verdict,
            "window_days":
                receipt.stats["window_days"],
            "eligible_contacts":
                pooled["eligible_contacts"],
            "containment_rate":
                pooled["containment_rate"],
            "claimed_resolution_rate":
                pooled["claimed_resolution_rate"],
            "verified_resolution_rate":
                pooled["verified_resolution_rate"],
            "verified_of_claimed_rate":
                pooled["verified_of_claimed_rate"],
            "verified_contacts":
                pooled["verified_contacts"],
            "censored_claimed_contacts":
                pooled["censored_claimed_contacts"],
            "repeat_contacts":
                pooled["repeat_contacts"],
            "repeat_contact_rate":
                pooled["repeat_contact_rate"],
            "journeys": burden["journeys"],
            "contacts_per_journey":
                burden["contacts_per_journey"],
            "contacts_per_verified_resolution":
                burden[
                    "contacts_per_verified_resolution"],
            "ranking_inversions":
                rankings["inversion_count"],
            "kendall_tau": rankings["kendall_tau"],
            "best_by_containment":
                rankings["best_by_containment"],
            "best_by_verified_resolution":
                rankings["best_by_verified_resolution"],
            "provenance": history.provenance,
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date,
        })
    return rows


__all__ = [
    "ContactRow", "JourneyHistory",
    "JourneyReceiptRun", "JourneyReceipt",
    "audit_journey_history", "audit_run",
    "agent_breakdown", "rank_agents",
    "compare_histories", "reference_runs",
    "labeled_rows", "wilson_interval", "quantile",
    "RATE_DENOMINATORS", "PRIOR_ART_REGISTRY",
    "SELECTED_PROVENANCE",
    "DEFAULT_WINDOW_DAYS",
    "MIN_CONTACTS_FOR_STABLE_RATE",
    "MIN_GROUP_FOR_RANKING",
]
