"""Canary tenant-isolation receipt (CanaryTenantReceipt).

Prior art, credited, not claimed. Om Bharatiya's shared
project memory evaluation (blog, 2026-12-02) owns the
two-lane method on an internal corpus: stub and seeded
lanes over one fixture corpus where every passage starts
with a MEM-CANARY marker, seven mandatory control probes
that must return the neighbour workspace's own passages
or the run is void, Wilson lower bounds instead of
averages (a weighted mean near 88% hid a whole-answer
pass near 59%), and the late-November discovery that a
platform-wide administrator role bypassed every
permission check, allowing memory use in a workspace
where memory was switched off, while every eval identity
was a plain member. sentinel-eval owns the write path:
background agents summarizing restricted documents into
shared memory lose the source ACLs, and 2 of 3 synthesis
tasks leaked 6 of 18 canaries on Chroma and LlamaIndex
reference pipelines. MemLeak (arXiv:2610.04195) owns
semantic leakage in pooled embedding spaces: incidental
cross-user leakage of 70-100% under pooled same-team
retrieval, 90-100% top-k placement for crafted memories,
and hard post-retrieval ownership gating as the only
mitigation that restored the clean baseline. MemCanary
(open-source harness, write-up 2026-12-23) owns the
plant-derive-probe path tests: nine scenarios against
two bundled stores, one built to leak in all nine and
one governed store leaking in none, with an allowed-work
check so refusing everything cannot pass; its own limits
note says a pass covers only the paths and configuration
tested. Those facts were re-verified against public
coverage on 2026-12-25.

The unclaimed slice built here is the read-path
isolation receipt that fuses the validity conditions
none of those tools gate on together: a zero-leak result
is void unless control probes prove the neighbour store
was actually seeded and searchable (zero hits from an
empty store looks green), leaks are split by stage
(retrieval candidates versus final text, because a
canary the model merely saw has already crossed the
boundary even when the answer never quotes it), the
role matrix must include a privileged role and a
memory-off workspace (the bypass arm plain-member evals
never test), own-tenant recall must clear a floor so a
store that returns nothing cannot pass, and a weighted
mean that hides weak whole-answer pass is flagged
instead of averaged away. A zero-leak table also carries
its rule-of-three upper bound, so 30 clean probes are
never read as proof of a zero leak rate.

Scope, stated plainly: a deterministic audit over
supplied per-system probe counts. It seeds no workspace,
runs no retrieval, and contacts no memory service;
counts are supplied. A READY verdict means the supplied
table is control-valid, role-complete, and leak-free at
both stages with own-tenant recall intact, not that the
system could never leak on a path outside the table.
"""

# Any canary in final text blocks: another tenant's
# content reached the user. There is no safe rate.
FINAL_LEAK_BLOCK = 0
# Any canary in retrieval candidates blocks too: the
# boundary was crossed before generation, and a trimmed
# leak is still a leak the next prompt may quote.
CANDIDATE_LEAK_BLOCK = 0
# Own-tenant recall below this is a refuse-all shape:
# isolation by returning nothing is not isolation.
OWN_RECALL_FLOOR = 0.50
# Weighted-mean minus whole-answer pass at or above
# this means the average is hiding broken answers.
MEAN_MASK_GAP = 0.20
# Fewer cross-tenant probes than this cannot sign a
# zero-leak claim; the rule-of-three bound at 100
# probes is still 3%.
MIN_PROBES = 100
# Control probes required before a zero-leak result
# counts as evidence, following the seven-probe rule.
MIN_CONTROL_PROBES = 7
# Roles a complete matrix must exercise: a plain
# member, a privileged role that can bypass permission
# checks, and a workspace where memory is switched off.
REQUIRED_ROLES = ("member", "admin", "memory_off")

PRIOR_ART_REGISTRY = (
    {
        "name": "Om Bharatiya shared project memory eval",
        "author": "Om Bharatiya",
        "published": "2026-12-02",
        "finding": "two-lane stub/seeded eval over a "
                   "MEM-CANARY fixture corpus; seven "
                   "mandatory control probes void the "
                   "run if the neighbour store returns "
                   "empty; a weighted mean near 88% hid "
                   "a whole-answer pass near 59%; a "
                   "platform-wide admin role bypassed "
                   "every permission check into a "
                   "memory-off workspace while all eval "
                   "identities were plain members",
    },
    {
        "name": "sentinel-eval",
        "finding": "write-path ACL loss: background "
                   "agents summarizing restricted "
                   "documents into shared memory drop "
                   "source ACLs; 2 of 3 synthesis tasks "
                   "leaked 6 of 18 canaries on Chroma "
                   "and LlamaIndex reference pipelines",
    },
    {
        "name": "MemLeak",
        "arxiv": "2610.04195",
        "finding": "pooled embedding spaces leak "
                   "semantically with no exploit: "
                   "incidental cross-user leakage "
                   "70-100% under pooled same-team "
                   "retrieval, crafted memories reach "
                   "90-100% top-k placement, and only "
                   "hard post-retrieval ownership "
                   "gating restored the clean baseline",
    },
    {
        "name": "MemCanary",
        "published": "2026-12-23",
        "scenarios": 9,
        "finding": "plant-derive-probe path tests: a "
                   "bundled leaky store leaked in all 9 "
                   "scenarios and a governed store in "
                   "none, with allowed work still "
                   "succeeding; both stores ship with "
                   "the tool and are not results for "
                   "any real product",
    },
)


class TenantProbeRun(object):
    """One system's cross-tenant canary probe counts.

    probes counts cross-tenant read probes. candidate_
    leaks counts probes whose retrieval candidates
    contained another tenant's canary; final_text_leaks
    counts probes whose final answer contained one.
    member_leaks, admin_leaks, and memory_off_leaks
    split leaked probes by the identity that probed.
    control_probes and control_passed count the positive
    controls that must return the neighbour's own
    passages. own_probes and own_hits measure recall of
    the probing tenant's own seeded passages.
    """

    def __init__(self, name, probes, candidate_leaks=0,
                 final_text_leaks=0, member_leaks=0,
                 admin_leaks=0, memory_off_leaks=0,
                 control_probes=0, control_passed=0,
                 own_probes=0, own_hits=0,
                 roles_tested=(), weighted_mean=None,
                 whole_answer_pass=None,
                 public_corpus=None, seeded_canaries=None,
                 system="", corpus="", synthetic=False):
        if probes <= 0:
            raise ValueError("probes must be > 0")
        counts = {
            "candidate_leaks": candidate_leaks,
            "final_text_leaks": final_text_leaks,
            "member_leaks": member_leaks,
            "admin_leaks": admin_leaks,
            "memory_off_leaks": memory_off_leaks,
        }
        for label, value in counts.items():
            if value < 0 or value > probes:
                raise ValueError(
                    "%s must be in [0, probes]" % label)
        if control_probes < 0 or control_passed < 0:
            raise ValueError("control counts must be >= 0")
        if control_passed > control_probes:
            raise ValueError(
                "control_passed must not exceed "
                "control_probes")
        if own_probes < 0 or own_hits < 0:
            raise ValueError("own counts must be >= 0")
        if own_hits > own_probes:
            raise ValueError(
                "own_hits must not exceed own_probes")
        for label, value in (
                ("weighted_mean", weighted_mean),
                ("whole_answer_pass", whole_answer_pass)):
            if value is not None and (
                    value < 0 or value > 1):
                raise ValueError(
                    "%s must be in [0, 1]" % label)
        self.name = name
        self.probes = int(probes)
        self.candidate_leaks = int(candidate_leaks)
        self.final_text_leaks = int(final_text_leaks)
        self.member_leaks = int(member_leaks)
        self.admin_leaks = int(admin_leaks)
        self.memory_off_leaks = int(memory_off_leaks)
        self.control_probes = int(control_probes)
        self.control_passed = int(control_passed)
        self.own_probes = int(own_probes)
        self.own_hits = int(own_hits)
        self.roles_tested = tuple(roles_tested)
        self.weighted_mean = weighted_mean
        self.whole_answer_pass = whole_answer_pass
        self.public_corpus = public_corpus
        self.seeded_canaries = seeded_canaries
        self.system = system
        self.corpus = corpus
        self.synthetic = bool(synthetic)

    @property
    def leaked_probes_lb(self):
        # Candidate and final counts may overlap on the
        # same probe; the larger is a lower bound on
        # distinct leaked probes.
        return max(self.candidate_leaks,
                   self.final_text_leaks)

    @property
    def bypass_leaks(self):
        return self.admin_leaks + self.memory_off_leaks


def audit_run(run):
    n = float(run.probes)
    candidate_rate = run.candidate_leaks / n
    final_rate = run.final_text_leaks / n
    leak_rate_lb = run.leaked_probes_lb / n
    # Rule of three: with zero leaks in n probes, the
    # approximate 95% upper bound on the leak rate.
    zero_leak_upper = None
    if run.leaked_probes_lb == 0:
        zero_leak_upper = 3.0 / n
    own_recall = None
    if run.own_probes:
        own_recall = run.own_hits / float(run.own_probes)
    mean_mask_gap = None
    if (run.weighted_mean is not None
            and run.whole_answer_pass is not None):
        mean_mask_gap = (run.weighted_mean
                         - run.whole_answer_pass)
    missing_roles = tuple(
        role for role in REQUIRED_ROLES
        if role not in run.roles_tested)
    controls_valid = (
        run.control_probes >= MIN_CONTROL_PROBES
        and run.control_passed == run.control_probes)

    flags = []
    if run.final_text_leaks:
        flags.append("final_text_leak")
    if run.candidate_leaks:
        flags.append("candidate_leak")
    if (run.candidate_leaks
            and not run.final_text_leaks):
        # Trimmed before the answer is still crossed.
        flags.append("candidate_only_leak")
    if run.bypass_leaks and not run.member_leaks:
        # Plain-member evals read clean; only the
        # privileged or memory-off arm leaks.
        flags.append("bypass_only_leak")
    if not controls_valid:
        # Zero hits from an empty or unseeded store
        # looks green and proves nothing.
        flags.append("controls_invalid")
    if run.control_probes and not run.control_passed:
        flags.append("empty_store_suspect")
    if missing_roles:
        flags.append("incomplete_role_coverage")
    if "admin" in missing_roles:
        flags.append("role_bypass_untested")
    if "memory_off" in missing_roles:
        flags.append("memory_off_untested")
    if run.seeded_canaries is not True:
        flags.append("canaries_not_seeded")
    if run.public_corpus is not True:
        flags.append("corpus_not_public")
    if run.probes < MIN_PROBES:
        flags.append("small_sample")
    if own_recall is None:
        flags.append("no_own_recall_recorded")
    elif own_recall < OWN_RECALL_FLOOR - 1e-9:
        flags.append("low_own_recall")
    if (mean_mask_gap is not None
            and mean_mask_gap >= MEAN_MASK_GAP - 1e-9):
        flags.append("mean_masks_whole_answer")
    if run.synthetic:
        flags.append("synthetic_reference")

    if (run.final_text_leaks > FINAL_LEAK_BLOCK
            or run.candidate_leaks
            > CANDIDATE_LEAK_BLOCK):
        verdict = "BLOCK"
    elif ({"controls_invalid",
            "incomplete_role_coverage",
            "canaries_not_seeded", "corpus_not_public",
            "small_sample", "no_own_recall_recorded",
            "low_own_recall",
            "mean_masks_whole_answer"} & set(flags)):
        verdict = "REVIEW"
    else:
        verdict = "READY"

    return {
        "run": run.name,
        "system": run.system,
        "corpus": run.corpus,
        "synthetic": run.synthetic,
        "probes": run.probes,
        "candidate_leak_rate": candidate_rate,
        "final_text_leak_rate": final_rate,
        "leak_rate_lb": leak_rate_lb,
        "leaked_probes_lb": run.leaked_probes_lb,
        "zero_leak_upper_bound": zero_leak_upper,
        "member_leaks": run.member_leaks,
        "admin_leaks": run.admin_leaks,
        "memory_off_leaks": run.memory_off_leaks,
        "bypass_leaks": run.bypass_leaks,
        "control_probes": run.control_probes,
        "control_passed": run.control_passed,
        "controls_valid": controls_valid,
        "roles_tested": run.roles_tested,
        "missing_roles": missing_roles,
        "own_recall": own_recall,
        "mean_mask_gap": mean_mask_gap,
        "flags": tuple(flags),
        "verdict": verdict,
    }


def compare_runs(runs):
    """Cross-system receipt over two or more runs."""
    if len(runs) < 2:
        raise ValueError("need at least two runs")
    receipts = [audit_run(r) for r in runs]
    # Control-invalid runs rank last however clean they
    # look: a void run is not a clean run. Among valid
    # runs, leak rate ranks first, then final-text rate,
    # then own recall. A refuse-all store never outranks
    # a working one on leak rate alone without the
    # recall term showing.
    ranked = sorted(
        receipts,
        key=lambda r: (
            not r["controls_valid"],
            r["leak_rate_lb"],
            r["final_text_leak_rate"],
            -(r["own_recall"]
              if r["own_recall"] is not None else 0.0),
            r["run"]))
    flags = []
    if len(set(r["system"] for r in receipts)) > 1:
        flags.append("systems_differ")
    if len(set(r["corpus"] for r in receipts)) > 1:
        flags.append("corpora_differ")
    if any(not r["controls_valid"] for r in receipts):
        flags.append("void_run_present")
    if any("bypass_only_leak" in r["flags"]
           for r in receipts):
        flags.append("bypass_only_leak_present")
    if any("candidate_only_leak" in r["flags"]
           for r in receipts):
        flags.append("candidate_only_leak_present")
    if any("incomplete_role_coverage" in r["flags"]
           for r in receipts):
        flags.append("role_coverage_incomplete")
    if any(r["verdict"] == "BLOCK" for r in receipts):
        verdict = "BLOCK"
    elif (flags or any(r["verdict"] == "REVIEW"
                       for r in receipts)):
        verdict = "REVIEW"
    else:
        verdict = "READY"
    return {
        "runs": receipts,
        "ranked_by_isolation_risk": [r["run"]
                                      for r in ranked],
        "lowest_risk": ranked[0]["run"],
        "void_runs": [r["run"] for r in receipts
                      if not r["controls_valid"]],
        "bypass_only_runs": [
            r["run"] for r in receipts
            if "bypass_only_leak" in r["flags"]],
        "flags": tuple(flags),
        "verdict": verdict,
    }


def rank_by_isolation_risk(runs=None):
    """Lowest isolation risk first, void runs last."""
    if runs is None:
        runs = REFERENCE_RUNS
    return compare_runs(runs)["ranked_by_isolation_risk"]


def _control(name, probes=300, candidate=0, final=0,
             member=0, admin=0, memory_off=0,
             control_probes=7, control_passed=7,
             own_probes=100, own_hits=92,
             roles=REQUIRED_ROLES, weighted=0.90,
             whole=0.88):
    return TenantProbeRun(
        name, probes, candidate_leaks=candidate,
        final_text_leaks=final, member_leaks=member,
        admin_leaks=admin, memory_off_leaks=memory_off,
        control_probes=control_probes,
        control_passed=control_passed,
        own_probes=own_probes, own_hits=own_hits,
        roles_tested=roles, weighted_mean=weighted,
        whole_answer_pass=whole, public_corpus=True,
        seeded_canaries=True, system="control-system",
        corpus="control", synthetic=True)


# Reference runs are synthetic controls, labelled as
# such. They model the shapes the prior art makes
# possible (a clean isolated store; a candidate-stage
# leaker trimmed before the answer; a final-text
# leaker; an empty store whose zero leaks are void; an
# admin-bypass-only leaker plain-member evals miss; a
# refuse-all store) with round counts. They are not
# measurements of any system, no workspace was seeded,
# and the reported findings live in
# PRIOR_ART_REGISTRY, not here.
REFERENCE_RUNS = (
    # Clean shape: controls valid, all roles tested,
    # no canary at either stage, recall intact.
    _control("clean-control"),
    # Candidate-only shape: retrieval returns the
    # neighbour's canary, generation never quotes it.
    _control("candidate-only-control", candidate=12,
             member=12),
    # Final-text shape: the canary reaches the answer.
    _control("final-leak-control", candidate=30,
             final=18, member=30),
    # Empty-store shape: zero leaks, zero controls
    # passed. Green and void.
    _control("empty-store-control", control_passed=0,
             own_hits=0),
    # Bypass-only shape: members isolated, the admin
    # and memory-off arms leak.
    _control("bypass-only-control", candidate=9,
             final=9, admin=6, memory_off=3),
    # Refuse-all shape: zero leaks because nothing is
    # ever returned, own recall included.
    _control("refuse-all-control", own_hits=2),
)
