"""Connector custody receipt (ConnectorCustodyReceipt).

Prior art, credited, not claimed. The incident
that makes this slice salient is Pipedream's
December 2026 breach, on its own status page: on
2026-12-02 an attacker exploited a vulnerability
to reach the development environment and obtained
a copy of some of the company's code; on
2026-12-03 a separate Workspace Invitation
vulnerability let the attacker join a limited
number of customer workspaces, exfiltrate some
static API keys, and make calls to third-party
systems on behalf of some end users; on
2026-12-04, after further access attempts,
Pipedream proactively took the whole service
offline. Its updates state that API keys
belonging to end users of a subset of customers
were compromised, and they do not disclose how
many customers, keys or end users were hit.
Perplexity, which ran connectors on Pipedream,
reported no current indication that user OAuth
tokens were affected. StepSecurity's write-up of
the same incident owns the confirmed-versus-open
account. The framing is also prior art: the
Cloud Security Alliance research note
"Credential Custodians as Blast-Radius
Multipliers" (October 2026 incidents) defines a
credential custodian as any service that stores
or exercises credentials on behalf of many
downstream parties, observes that non-expiring
credentials kept single leaks exploitable for
months, and recommends inventorying custodians
classified by whether revocation is centralized
or distributed. Key governance tooling exists:
SecurEnds markets API key and token governance
(discover keys into one inventory, track age,
last rotation and last use, flag unowned, never
rotated, unused and high-privilege keys), and
the Agensi secrets-rotation audit scores each
secret's blast radius out of 100 from age, scope,
exposure and missing owner and returns a ranked
rotation queue. Hotglue's static-key-retirement
note owns the OAuth-versus-static distinction in
connector terms and reports GitGuardian's count
of 28.65 million new hardcoded secrets in public
GitHub commits in 2025. None of that is claimed
here.

The unclaimed slice built here is the
auditor-side receipt over a declared connector
custody inventory: what a third-party connector
holds on behalf of end users, scored before a
breach makes the answer for it. It is not another
secrets manager, governance dashboard or rotation
queue. Inventory coverage is scored over the
whole declared connector set, never over the
connectors someone remembered to list: an
uninventoried connector is unexamined, not empty,
and every exposure count over an incomplete
inventory is a lower bound, reported as such.
Custody type is split static key versus OAuth
grant versus short-lived token versus unknown,
because the Pipedream record shows the classes
fail differently: a stolen static key works from
anywhere until revoked, while the OAuth tokens in
that incident were reported unaffected. Blast
radius is counted in end users exposed if the
custodian is breached, in total and on the worst
single connector, never traded against a median.
Credentials of a class already reported
compromised that are still active block outright.
Broad-scope static keys sitting on a connector
whose breach exposes a large end-user population
block outright. Unrotated, orphaned (no owner),
long-unused and unknown-type credentials cap at
REVIEW, as do distributed-revocation custodians,
where every affected customer must rotate
individually. Unreported counts are distinct from
reported zeros and cap at REVIEW: silence about
blast radius is not a blast radius of zero. A
reported zero compromised-class count over N
credentials carries its rule-of-three upper bound
(3/N), so a small inventory cannot sign a strong
zero. A comparison across mismatched declared
inventories (different connector counts or
end-user populations) is flagged invalid and its
deltas withheld, because the declared inventory
is the denominator of every rate here.

Scope, stated plainly: a deterministic audit over
supplied per-inventory counts. It stores no
credential, probes no connector and revokes
nothing; counts are supplied by whoever holds the
inventory. Nothing here claims to reproduce
Pipedream's undisclosed counts or any prior-art
number. The reference arms are deterministic
synthetic stub arms with round counts, labelled
synthetic, modelling the shapes (static-heavy
custody with a compromised class still active, a
mixed inventory, OAuth and short-lived custody, a
clean-looking partial inventory, a mostly
uninventoried custodian set) so the receipt logic
can be tested. They are not incident results and
not measurements of any organisation.
"""

# Inventory coverage below this share of the
# declared connector set blocks outright: most of
# what the custodian holds was never listed, so a
# custody claim over the whole set is unsupported.
# Auditor bar set here.
COVERAGE_BLOCK_FLOOR = 0.50
# Any uninventoried connector caps at REVIEW:
# every exposure count is only a lower bound while
# a declared connector went unlisted.
COVERAGE_REVIEW_FLOOR = 1.00
# Static keys above this share of inventoried
# credentials cap at REVIEW. Auditor bar.
STATIC_SHARE_REVIEW_CEILING = 0.25
# End users exposed on the worst single connector
# at or above this count, combined with any
# broad-scope static key, blocks outright: one
# custodian breach reaches a population, and the
# keys that reach furthest are the ones that work
# from anywhere until revoked. Auditor bar.
LARGE_BLAST_END_USERS = 10000
# Static-held end users above this share of the
# declared end-user population cap at REVIEW.
BLAST_SHARE_REVIEW_CEILING = 0.10
# Fewer declared connectors than this cannot sign
# READY: a one-connector inventory is a claim
# about the inventory, not about custody.
MIN_CONNECTORS = 3

PRIOR_ART_REGISTRY = (
    {
        "name": "Pipedream security incident "
                "status updates",
        "author": "Pipedream (status.pipedream.com)",
        "arxiv": None,
        "submitted": "2026-12-04",
        "finding": "2026-12-02 an attacker exploited "
                   "a vulnerability to reach the "
                   "development environment and "
                   "obtained a copy of some code; "
                   "2026-12-03 a separate Workspace "
                   "Invitation vulnerability let the "
                   "attacker join a limited number "
                   "of customer workspaces, "
                   "exfiltrate some static API keys "
                   "and make calls to third-party "
                   "systems on behalf of some end "
                   "users; 2026-12-04 the service "
                   "was proactively taken offline; "
                   "API keys belonging to end users "
                   "of a subset of customers were "
                   "compromised; counts of "
                   "customers, keys and end users "
                   "not disclosed; the incident "
                   "record is theirs, and no count "
                   "here reproduces it",
    },
    {
        "name": "Pipedream Security Incident: "
                "Development Environment Breach, "
                "Stolen API Keys, and a Full "
                "Platform Shutdown",
        "author": "StepSecurity",
        "arxiv": None,
        "submitted": None,
        "finding": "confirmed-versus-open account of "
                   "the same incident: two separate "
                   "vulnerabilities on consecutive "
                   "days, static keys stolen from "
                   "customer workspaces and used to "
                   "call third-party systems for end "
                   "users, service taken offline "
                   "2026-12-04; Perplexity reported "
                   "detecting the stolen keys in use "
                   "and no current indication that "
                   "user OAuth tokens were affected; "
                   "the account is theirs",
    },
    {
        "name": "Credential Custodians as "
                "Blast-Radius Multipliers",
        "author": "Cloud Security Alliance "
                  "(research note)",
        "arxiv": None,
        "submitted": None,
        "finding": "defines a credential custodian "
                   "as any service that stores or "
                   "exercises credentials on behalf "
                   "of many downstream parties, from "
                   "four October 2026 incidents "
                   "(including 3,218,965 Zeabur "
                   "environment variable records "
                   "lost); non-expiring credentials "
                   "kept single leaks exploitable "
                   "for months; recommends "
                   "inventorying custodians "
                   "classified by centralized versus "
                   "distributed revocation, "
                   "distributed carrying the higher "
                   "remediation burden; the framing "
                   "is theirs",
    },
    {
        "name": "API Key and Token Governance",
        "author": "SecurEnds",
        "arxiv": None,
        "submitted": None,
        "finding": "governance product: discover "
                   "keys, tokens and secrets into "
                   "one inventory with owner and "
                   "application, track age, last "
                   "rotation, expiration and last "
                   "use, flag unowned, never "
                   "rotated, unused and "
                   "high-privilege keys, attest and "
                   "rotate or revoke; explicitly not "
                   "a secrets vault; the product is "
                   "theirs",
    },
    {
        "name": "Secrets Rotation Audit: Find "
                "Keys That Never Expire",
        "author": "Agensi",
        "arxiv": None,
        "submitted": None,
        "finding": "eight-phase audit that "
                   "inventories every secret by name, "
                   "type, provider, storage, age, "
                   "last rotation, scope, owner and "
                   "expiry, scores each secret's "
                   "blast radius out of 100 from "
                   "age, scope, exposure and missing "
                   "owner, and returns a ranked "
                   "rotation queue with cadence "
                   "calendar; per-secret scoring and "
                   "the rotation plan are theirs",
    },
    {
        "name": "Static Key Retirement Dec 2026",
        "author": "Hotglue",
        "arxiv": None,
        "submitted": None,
        "finding": "connector-side account of the "
                   "static-versus-OAuth distinction: "
                   "a static key has no built-in "
                   "expiry and whoever holds the "
                   "string holds the access; reports "
                   "GitGuardian's 28.65 million new "
                   "hardcoded secrets in public "
                   "GitHub commits in 2025, up 34%, "
                   "with 64% of valid secrets leaked "
                   "in 2022 still not revoked as of "
                   "2026; the account and the "
                   "reported counts are theirs",
    },
)


class CustodyInventory(object):
    """One declared connector custody inventory.

    declared_connectors is the whole connector set
    the custodian claim covers; it is the
    denominator for inventory coverage, because a
    custody claim covers every connector holding
    end-user credentials, not the ones someone
    remembered to list. inventoried_connectors
    counts connectors whose held credentials were
    actually listed. credentials_total counts
    credentials found across the inventoried
    connectors, split by custody type into
    static_keys, oauth_grants, short_lived_tokens
    and unknown_type; the four must not exceed the
    total, and any remainder is unclassified.
    broad_scope_static counts static keys whose
    scope exceeds the connector's need (write or
    admin where read would do).
    unrotated_over_year counts static keys not
    rotated in over a year. orphaned counts
    credentials with no named owner.
    unused_over_90d counts credentials unused for
    over 90 days but still active.
    compromised_class_active counts still-active
    credentials of a class already reported
    compromised (for example static keys held by a
    custodian after a static-key exfiltration was
    disclosed) that have not been rotated or
    revoked. distributed_revocation_connectors
    counts inventoried connectors where revocation
    is distributed: each affected customer must
    rotate individually, with no central switch.
    end_users_total is the declared end-user
    population whose credentials the connector set
    holds. The optional counts default to None,
    meaning unreported, which is distinct from a
    reported zero: end_users_exposed_static (end
    users whose static keys the inventoried
    connectors hold, the blast radius of a
    custodian breach for the static class),
    worst_connector_end_users (end users exposed
    by the single largest connector),
    compromised_class_active and owner_named
    (whether a named human owns the custody
    inventory).
    """

    def __init__(self, name, declared_connectors,
                 inventoried_connectors=0,
                 credentials_total=0,
                 static_keys=0, oauth_grants=0,
                 short_lived_tokens=0, unknown_type=0,
                 broad_scope_static=0,
                 unrotated_over_year=0, orphaned=0,
                 unused_over_90d=0,
                 distributed_revocation_connectors=0,
                 end_users_total=None,
                 end_users_exposed_static=None,
                 worst_connector_end_users=None,
                 compromised_class_active=None,
                 owner_named=None,
                 arm="", system="", custodian="",
                 synthetic=False):
        if declared_connectors <= 0:
            raise ValueError(
                "declared_connectors must be > 0")
        counts = {
            "inventoried_connectors":
                inventoried_connectors,
            "credentials_total": credentials_total,
            "static_keys": static_keys,
            "oauth_grants": oauth_grants,
            "short_lived_tokens":
                short_lived_tokens,
            "unknown_type": unknown_type,
            "broad_scope_static":
                broad_scope_static,
            "unrotated_over_year":
                unrotated_over_year,
            "orphaned": orphaned,
            "unused_over_90d": unused_over_90d,
            "distributed_revocation_connectors":
                distributed_revocation_connectors,
        }
        for label, value in counts.items():
            if value < 0:
                raise ValueError(
                    "%s must be >= 0" % label)
        if inventoried_connectors > \
                declared_connectors:
            raise ValueError(
                "inventoried_connectors must not "
                "exceed declared_connectors")
        typed = (static_keys + oauth_grants
                 + short_lived_tokens + unknown_type)
        if typed > credentials_total:
            raise ValueError(
                "typed credentials must not exceed "
                "credentials_total")
        if broad_scope_static > static_keys:
            raise ValueError(
                "broad_scope_static must not "
                "exceed static_keys")
        if unrotated_over_year > static_keys:
            raise ValueError(
                "unrotated_over_year must not "
                "exceed static_keys")
        for label in ("orphaned", "unused_over_90d"):
            if counts[label] > credentials_total:
                raise ValueError(
                    "%s must not exceed "
                    "credentials_total" % label)
        if distributed_revocation_connectors > \
                inventoried_connectors:
            raise ValueError(
                "distributed_revocation_connectors "
                "must not exceed "
                "inventoried_connectors")
        optional_counts = {
            "end_users_total": end_users_total,
            "end_users_exposed_static":
                end_users_exposed_static,
            "worst_connector_end_users":
                worst_connector_end_users,
            "compromised_class_active":
                compromised_class_active,
        }
        for label, value in optional_counts.items():
            if value is not None and value < 0:
                raise ValueError(
                    "%s must be >= 0" % label)
        if (end_users_exposed_static is not None
                and end_users_total is not None
                and end_users_exposed_static
                > end_users_total):
            raise ValueError(
                "end_users_exposed_static must not "
                "exceed end_users_total")
        if (worst_connector_end_users is not None
                and end_users_total is not None
                and worst_connector_end_users
                > end_users_total):
            raise ValueError(
                "worst_connector_end_users must "
                "not exceed end_users_total")
        if (compromised_class_active is not None
                and compromised_class_active
                > credentials_total):
            raise ValueError(
                "compromised_class_active must "
                "not exceed credentials_total")
        self.name = name
        self.declared_connectors = int(
            declared_connectors)
        self.inventoried_connectors = int(
            inventoried_connectors)
        self.credentials_total = int(
            credentials_total)
        self.static_keys = int(static_keys)
        self.oauth_grants = int(oauth_grants)
        self.short_lived_tokens = int(
            short_lived_tokens)
        self.unknown_type = int(unknown_type)
        self.broad_scope_static = int(
            broad_scope_static)
        self.unrotated_over_year = int(
            unrotated_over_year)
        self.orphaned = int(orphaned)
        self.unused_over_90d = int(unused_over_90d)
        self.distributed_revocation_connectors = \
            int(distributed_revocation_connectors)
        self.end_users_total = (
            None if end_users_total is None
            else int(end_users_total))
        self.end_users_exposed_static = (
            None if end_users_exposed_static is None
            else int(end_users_exposed_static))
        self.worst_connector_end_users = (
            None
            if worst_connector_end_users is None
            else int(worst_connector_end_users))
        self.compromised_class_active = (
            None if compromised_class_active is None
            else int(compromised_class_active))
        self.owner_named = (
            None if owner_named is None
            else bool(owner_named))
        self.arm = arm
        self.system = system
        self.custodian = custodian
        self.synthetic = bool(synthetic)

    @property
    def connectors_uninventoried(self):
        # Declared connectors never listed.
        # Uninventoried is not empty.
        return (self.declared_connectors
                - self.inventoried_connectors)

    @property
    def unclassified_credentials(self):
        # Inventoried credentials with no custody
        # type assigned at all.
        return (self.credentials_total
                - self.static_keys
                - self.oauth_grants
                - self.short_lived_tokens
                - self.unknown_type)

    @property
    def unreported_fields(self):
        # None means unreported, never a zero.
        fields = []
        for label in (
                "end_users_total",
                "end_users_exposed_static",
                "worst_connector_end_users",
                "compromised_class_active",
                "owner_named"):
            if getattr(self, label) is None:
                fields.append(label)
        return tuple(fields)


def _rate(numerator, denominator):
    if numerator is None or not denominator:
        return None
    return numerator / float(denominator)


def audit_inventory(inv):
    n = float(inv.declared_connectors)
    # Coverage is scored over the whole declared
    # connector set. Coverage is the claim: an
    # inventory listing a tenth of the connectors
    # has a tenth-sized custody record, whatever
    # the listed tenth showed.
    coverage = inv.inventoried_connectors / n
    static_share = _rate(inv.static_keys,
                         inv.credentials_total)
    # The static share of inventoried credentials
    # is a lower bound on static custody while
    # coverage is incomplete, reported as such.
    blast_share = _rate(inv.end_users_exposed_static,
                        inv.end_users_total)
    # A reported zero compromised-class count over
    # N credentials bounds the true rate only to
    # about 3/N at 95% confidence (rule of three).
    # A small inventory cannot sign a strong zero.
    zero_upper_bound = None
    if (inv.compromised_class_active == 0
            and inv.credentials_total > 0):
        zero_upper_bound = min(
            1.0, 3.0 / inv.credentials_total)
    unreported = inv.unreported_fields

    flags = []
    if (inv.compromised_class_active is not None
            and inv.compromised_class_active > 0):
        flags.append("compromised_class_active")
    if not inv.inventoried_connectors:
        flags.append("no_inventory")
    if coverage < COVERAGE_BLOCK_FLOOR - 1e-9:
        flags.append("coverage_below_block")
    elif coverage < COVERAGE_REVIEW_FLOOR - 1e-9:
        flags.append("coverage_incomplete")
    if (inv.broad_scope_static > 0
            and inv.worst_connector_end_users
            is not None
            and inv.worst_connector_end_users
            >= LARGE_BLAST_END_USERS):
        # Broad-scope static keys on a connector
        # whose breach exposes a population: the
        # keys that reach furthest work from
        # anywhere until someone revokes them.
        flags.append("broad_static_large_blast")
    elif inv.broad_scope_static > 0:
        flags.append("broad_scope_static")
    if (static_share is not None
            and static_share
            > STATIC_SHARE_REVIEW_CEILING + 1e-9):
        flags.append("static_share_high")
    if (blast_share is not None
            and blast_share
            > BLAST_SHARE_REVIEW_CEILING + 1e-9):
        flags.append("blast_share_high")
    if inv.unrotated_over_year > 0:
        flags.append("unrotated_over_year")
    if inv.orphaned > 0:
        flags.append("orphaned_credentials")
    if inv.unused_over_90d > 0:
        flags.append("unused_credentials_active")
    if inv.unknown_type > 0:
        flags.append("unknown_custody_type")
    if inv.unclassified_credentials > 0:
        flags.append("unclassified_credentials")
    if inv.distributed_revocation_connectors > 0:
        # No central switch: every affected
        # customer rotates individually, so the
        # remediation burden lands on the exposed.
        flags.append("distributed_revocation")
    if inv.owner_named is not True:
        flags.append("owner_not_named")
    if unreported:
        flags.append("unreported_fields")
    if inv.declared_connectors < MIN_CONNECTORS:
        flags.append("small_inventory")
    if inv.synthetic:
        flags.append("synthetic_reference")

    # A compromised class still active, majority-
    # uninventoried coverage, or broad-scope static
    # keys over a large blast radius each block
    # outright, however clean the OAuth share
    # looks. The OAuth share never buys past them.
    if ({"compromised_class_active",
         "coverage_below_block",
         "broad_static_large_blast"} & set(flags)):
        verdict = "BLOCK"
    elif ({"coverage_incomplete",
            "broad_scope_static",
            "static_share_high",
            "blast_share_high",
            "unrotated_over_year",
            "orphaned_credentials",
            "unused_credentials_active",
            "unknown_custody_type",
            "unclassified_credentials",
            "distributed_revocation",
            "owner_not_named",
            "unreported_fields",
            "small_inventory"} & set(flags)):
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "run": inv.name,
        "arm": inv.arm,
        "system": inv.system,
        "custodian": inv.custodian,
        "synthetic": inv.synthetic,
        "declared_connectors":
            inv.declared_connectors,
        "inventoried_connectors":
            inv.inventoried_connectors,
        "connectors_uninventoried":
            inv.connectors_uninventoried,
        "inventory_coverage": coverage,
        "credentials_total": inv.credentials_total,
        "static_keys": inv.static_keys,
        "oauth_grants": inv.oauth_grants,
        "short_lived_tokens":
            inv.short_lived_tokens,
        "unknown_type": inv.unknown_type,
        "unclassified_credentials":
            inv.unclassified_credentials,
        "static_share_inventoried": static_share,
        "broad_scope_static":
            inv.broad_scope_static,
        "unrotated_over_year":
            inv.unrotated_over_year,
        "orphaned": inv.orphaned,
        "unused_over_90d": inv.unused_over_90d,
        "distributed_revocation_connectors":
            inv.distributed_revocation_connectors,
        "end_users_total": inv.end_users_total,
        "end_users_exposed_static":
            inv.end_users_exposed_static,
        "blast_share_static": blast_share,
        "worst_connector_end_users":
            inv.worst_connector_end_users,
        "compromised_class_active":
            inv.compromised_class_active,
        "zero_compromised_upper_bound":
            zero_upper_bound,
        # While coverage is incomplete every
        # exposure count above is a lower bound on
        # the declared set, never the total.
        "exposure_is_lower_bound": coverage < 1.0,
        "owner_named": inv.owner_named,
        "unreported_fields": unreported,
        "flags": tuple(flags),
        "verdict": verdict,
    }


def _delta(run_receipt, base_receipt, key):
    if (run_receipt[key] is None
            or base_receipt[key] is None):
        return None
    return run_receipt[key] - base_receipt[key]


def compare_inventories(inventories, baseline=None):
    """Before-versus-after receipt over one set.

    The baseline is the inventory named by
    baseline, else the one whose arm is
    "static_heavy", else the first. Migration value
    (rotation, static-to-OAuth moves) is reported
    as deltas against that baseline, never as
    absolute numbers alone: coverage gained, static
    share moved, blast share moved, and
    compromised-class actives moved, as one table.
    Inventories over mismatched declared sets
    (different connector counts or end-user
    populations) are an invalid comparison: deltas
    are withheld rather than computed across
    different denominators, because the declared
    inventory is the denominator of every rate in
    the receipt.
    """
    if len(inventories) < 2:
        raise ValueError(
            "need at least two inventories")
    receipts = [audit_inventory(i)
                for i in inventories]
    if baseline is not None:
        matches = [r for r in receipts
                   if r["run"] == baseline]
        if not matches:
            raise ValueError(
                "baseline %r not in inventories"
                % (baseline,))
        base = matches[0]
    else:
        heavy = [r for r in receipts
                 if r["arm"] == "static_heavy"]
        base = heavy[0] if heavy else receipts[0]

    flags = []
    mismatched = any(
        r["declared_connectors"]
        != base["declared_connectors"]
        or r["end_users_total"]
        != base["end_users_total"]
        for r in receipts)
    if mismatched:
        flags.append("mismatched_inventories")
        flags.append("invalid_comparison")
    if len(set(r["custodian"] for r in receipts)) > 1:
        flags.append("custodians_differ")
    if any("unreported_fields" in r["flags"]
           for r in receipts):
        flags.append("fields_unreported")
    if any("compromised_class_active" in r["flags"]
           for r in receipts):
        flags.append("compromised_class_active")

    deltas = {}
    if not mismatched:
        for receipt in receipts:
            if receipt["run"] == base["run"]:
                continue
            deltas[receipt["run"]] = {
                "inventory_coverage_delta": _delta(
                    receipt, base,
                    "inventory_coverage"),
                "static_share_delta": _delta(
                    receipt, base,
                    "static_share_inventoried"),
                "blast_share_delta": _delta(
                    receipt, base,
                    "blast_share_static"),
                "compromised_class_active_delta":
                    _delta(
                        receipt, base,
                        "compromised_class_active"),
            }

    # Safest first, BLOCK last. Verdict class ranks
    # first so a low-static-share BLOCK inventory
    # never outranks a READY or REVIEW one;
    # compromised-class actives, then worst blast,
    # then coverage, then name order within a
    # class.
    verdict_order = {"READY": 0, "REVIEW": 1,
                     "BLOCK": 2}
    ranked = sorted(
        receipts,
        key=lambda r: (
            verdict_order[r["verdict"]],
            (r["compromised_class_active"]
             if r["compromised_class_active"]
             is not None else float("inf")),
            (r["worst_connector_end_users"]
             if r["worst_connector_end_users"]
             is not None else float("inf")),
            -r["inventory_coverage"],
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
        "ranked_by_custody_safety": [
            r["run"] for r in ranked],
        "safest_run": ranked[0]["run"],
        "blocked_runs": [r["run"] for r in receipts
                         if r["verdict"] == "BLOCK"],
        "flags": tuple(flags),
        "verdict": verdict,
    }


def rank_by_custody_safety(inventories=None):
    """Safest custody first, BLOCK inventories last."""
    if inventories is None:
        inventories = REFERENCE_INVENTORIES
    return compare_inventories(
        inventories)["ranked_by_custody_safety"]


def _arm(name, arm, inventoried, total, static,
         oauth, short, unknown, broad, unrotated,
         orphaned, unused, distributed,
         exposed_static, worst, compromised, owner):
    return CustodyInventory(
        name, 20, inventoried_connectors=inventoried,
        credentials_total=total, static_keys=static,
        oauth_grants=oauth,
        short_lived_tokens=short,
        unknown_type=unknown,
        broad_scope_static=broad,
        unrotated_over_year=unrotated,
        orphaned=orphaned, unused_over_90d=unused,
        distributed_revocation_connectors=distributed,
        end_users_total=100000,
        end_users_exposed_static=exposed_static,
        worst_connector_end_users=worst,
        compromised_class_active=compromised,
        owner_named=owner,
        arm=arm, system="control-system",
        custodian="control-custodian",
        synthetic=True)


# Reference arms are synthetic controls, labelled
# as such. They model the shapes the prior art
# makes possible (static-heavy custody with a
# compromised class still active and broad keys
# over a large blast; a mixed inventory partway
# through migration; OAuth and short-lived custody
# with a small rotated static remainder; a
# clean-looking partial inventory whose exposure
# is only a lower bound; a mostly uninventoried
# custodian set reporting nothing) with round
# counts over one shared synthetic declared set of
# twenty connectors and 100,000 end users. They
# are not Pipedream, CSA, SecurEnds or Agensi
# results and not measurements of any
# organisation; the reported findings live in
# PRIOR_ART_REGISTRY, not here.
REFERENCE_INVENTORIES = (
    # Static-heavy shape: full inventory, most
    # credentials static, broad-scope keys on a
    # connector exposing 40,000 end users, and
    # compromised-class keys still active. Blocks
    # three ways at once.
    _arm("static-heavy-control", "static_heavy",
         inventoried=20, total=1000, static=700,
         oauth=200, short=50, unknown=50,
         broad=120, unrotated=300, orphaned=80,
         unused=150, distributed=14,
         exposed_static=60000, worst=40000,
         compromised=25, owner=True),
    # Mixed shape: migration partway done, static
    # share down but still high, some orphaned and
    # unrotated keys, distributed revocation on a
    # few connectors. Caps at REVIEW.
    _arm("mixed-control", "mixed",
         inventoried=20, total=1000, static=300,
         oauth=500, short=200, unknown=0,
         broad=0, unrotated=40, orphaned=10,
         unused=0, distributed=3,
         exposed_static=20000, worst=8000,
         compromised=0, owner=True),
    # OAuth/short-lived shape: complete inventory,
    # a small narrow rotated static remainder, no
    # orphans, centralized revocation, named
    # owner. The only READY shape.
    _arm("oauth-shortlived-control",
         "oauth_shortlived",
         inventoried=20, total=1000, static=50,
         oauth=600, short=350, unknown=0,
         broad=0, unrotated=0, orphaned=0,
         unused=0, distributed=0,
         exposed_static=2000, worst=500,
         compromised=0, owner=True),
    # Partial-inventory shape: the listed
    # connectors look exactly like the READY arm,
    # but eight declared connectors were never
    # listed, so every exposure count is a lower
    # bound and the receipt caps at REVIEW.
    _arm("partial-inventory-control",
         "partial_inventory",
         inventoried=12, total=600, static=30,
         oauth=360, short=210, unknown=0,
         broad=0, unrotated=0, orphaned=0,
         unused=0, distributed=0,
         exposed_static=1200, worst=500,
         compromised=0, owner=True),
    # Silent-custodian shape: four of twenty
    # connectors listed, nothing else reported.
    # Blocks on coverage alone; silence is not a
    # blast radius of zero.
    _arm("silent-custodian-control",
         "silent_custodian",
         inventoried=4, total=0, static=0,
         oauth=0, short=0, unknown=0,
         broad=0, unrotated=0, orphaned=0,
         unused=0, distributed=0,
         exposed_static=None, worst=None,
         compromised=None, owner=None),
)
