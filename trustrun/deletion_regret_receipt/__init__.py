"""Deletion regret receipt.

Prior art, credited, not claimed. Seagate's 2026 State of Data
Value report (released 2026-12-01, announced 2026-12-08; Recon
Analytics survey of 2,537 enterprise technology decision-makers)
owns the survey findings: 83% of organisations deleted, restricted,
archived, or reduced retention for cost or capacity reasons, 55%
later needed data that had been deleted or moved to inaccessible
storage, half reported losses around $1 million per deletion
occurrence, 54% said IT operations and storage administrators
largely decide what is deleted, and only 53% conducted a formal
future-value assessment before deciding. Those figures are
self-reported survey results from a storage vendor, not audited
measurements, and none of them enters the math here. Retention
compliance calculators own schedule-coverage and over-retention
scoring. Stochastic retention-policy models own multi-period
policy optimisation over regulatory and utility states. Decision
theory owns quasi-option value and the expected value of perfect
information for irreversible choices. AI data-tiering and
placement products own moving data between tiers. None of that
work, its surveys, models, or products is claimed here.

The unclaimed slice built here is the open, deterministic,
practitioner claim-support receipt over supplied rows only. One
case supplies dataset rows (current storage cost per year, and
optionally archive cost per year, the probability the data is
needed again within the horizon, the loss if it is needed and
gone, restore and delay costs if it is archived instead, legal
hold and retention-floor state, whether a future-value assessment
was done, who decided, and the proposed action) plus a horizon in
years and any headline claims. The receipt never deletes, archives,
or restores anything, never estimates a need probability or a loss
the rows do not supply, and never treats the survey percentages
above as a probability for any supplied dataset. What it
recomputes is the arithmetic a deletion headline has to survive:
the saving from deleting over the horizon, the expected regret
(need probability times effective loss), the net of deleting and
of archiving against keeping, the break-even need probability at
which deletion stops paying, the largest loss deletion can absorb
at the supplied probability, the archive-versus-delete crossover
probability, a saving-versus-regret frontier over fixed need
probabilities, and whether the headline claims survive those
numbers and the governance state of the row.

Counting bases, stated once. All money is in one supplied currency
unit; the receipt converts nothing. Costs are per year and are
multiplied by the horizon with no discounting and no inflation, so
a saving is a nominal horizon total, not a present value. The need
probability is the probability of needing the data at least once
within the whole horizon, not per year; a per-year probability
supplied as if it were a horizon probability understates regret
and the receipt cannot detect that. Expected regret from deleting
is need probability times effective loss. Effective loss is the
supplied loss, capped at the supplied regeneration cost when the
row says the data is regenerable and supplies that cost, because
regenerating is then the cheaper way back; a regeneration cost on
a row marked not regenerable is a contradiction and raises. Net
delete is horizon saving minus expected regret; positive favours
deleting over keeping on the supplied numbers alone. Break-even
need probability is horizon saving divided by effective loss; it
can exceed 1, which means deletion pays even if need is certain,
and it is reported raw rather than capped. Archive saving is keep
cost minus archive cost over the horizon. Expected archive regret
is need probability times restore cost plus delay loss; both must
be supplied, because an archive with no priced restore path is not
a priced alternative. Net archive is archive saving minus expected
archive regret. The crossover probability is archive horizon cost
divided by effective loss minus archive loss per need; above it
archiving beats deleting, below it deleting beats archiving, and
it is None when archiving loses at least as much per need as
deleting, because then no probability makes archiving win on
regret. The frontier reports net delete at fixed need
probabilities 0, 0.01, 0.05, 0.1, 0.25, 0.5, and 1 from the same
formula; those probabilities are auditor grid points, not
estimates. Undefined quantities are None, never zero and never
guessed. Aggregate totals are None when any dataset in the case is
unmeasured for that quantity, because a partial sum dressed as a
total is how deletion savings get overstated; measured subtotals
are reported separately under their own names. Duplicate dataset
ids are rejected, because per-row accounting needs unique rows. A
claim naming a dataset that was not supplied blocks by name,
because the claim was presented and the receipt judges it.

Headline checks block by name, and independent reasons stack, so
one claim can carry several named blocks. A delete-safe claim
blocks when the dataset is under legal hold, when its age is below
a supplied retention floor, when expected regret meets or exceeds
the saving, when need probability or loss was not supplied so
regret is unmeasured, when no future-value assessment is recorded,
or when the decision sits with storage or IT operations alone with
no business co-sign, because those are exactly the silo conditions
the credited survey describes. An archive-better claim blocks when
archiving is unmeasured, when net archive does not beat net delete
and keeping, or when the dataset is under a legal hold that the
archive move would break access to; legal hold is stated per row
as blocking deletion, and archiving under hold blocks only when the
row says archive breaks hold access. A net-saving claim blocks
when the claimed annual saving differs from the recomputed annual
net (saving minus expected regret, divided by the horizon) by more
than tolerance, or when that net is unmeasured; claiming the gross
storage saving as the net saving is the common form of this block
and is named as such when the claim matches the gross figure. A
claimed headline value blocks when its label names no quantity this
receipt recomputes, when the named quantity is unmeasured, or when
the value differs from the recomputed one by more than tolerance.
Generic headline labels (success, overall, headline, and similar)
always block, because they name no recomputed quantity. Malformed
claims raise, because a claim that cannot be read cannot be judged.

Structural findings need no claim. Proposing deletion of a dataset
under legal hold or below its retention floor blocks outright.
Proposing deletion or archiving with unmeasured regret, without a
future-value assessment, with a silo decision maker, or with no
decision maker stated is a review. Proposing an action whose
recomputed net is negative blocks, because the supplied numbers
themselves contradict the proposal. An archive tier priced at or
above current storage is a review. An empty case is a review,
never a pass.

Verdicts are BLOCK when any block fired, REVIEW when no block
fired but a review did, and READY only when neither fired. READY
means the supplied rows and claims are internally consistent on
the stated bases. It does not mean deleting is wise, lawful, or
safe in the world; the need probability and the loss are only as
good as whoever supplied them.
"""

import math

__all__ = [
    "DatasetRow", "SummaryRow", "DeletionRegretRun",
    "DeletionRegretReceipt", "audit_deletion_regret", "audit_run",
    "deletion_regret_breakdown", "summary", "reference_scenarios",
    "reference_runs", "labeled_rows", "QUANTITY_BASES",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS", "GENERIC_LABELS",
    "SILO_DECISION_MAKERS", "FRONTIER_PROBABILITIES",
    "MAX_CLAIM_REL_GAP", "MAX_CLAIM_GAP",
]

MAX_CLAIM_REL_GAP = 0.01
MAX_CLAIM_GAP = 1.0

FRONTIER_PROBABILITIES = (0.0, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0)

SILO_DECISION_MAKERS = frozenset([
    "storage_admin", "storage_administrator", "it_ops",
    "it_operations", "storage_team", "infrastructure",
])

GENERIC_LABELS = frozenset([
    "success", "overall", "headline", "score", "result",
    "savings", "saving", "value", "impact", "efficiency",
    "optimisation", "optimization", "total", "net", "regret",
])

CLAIM_LABELS = {
    "total_keep_cost": "keep cost over the horizon, all datasets",
    "total_delete_saving": "gross delete saving over the horizon",
    "total_expected_regret_delete": "expected regret of deleting",
    "total_net_delete": "net of deleting against keeping",
    "total_archive_saving": "gross archive saving over the horizon",
    "total_expected_regret_archive": "expected regret of archiving",
    "total_net_archive": "net of archiving against keeping",
    "total_datasets": "number of dataset rows supplied",
    "measured_delete_count": "datasets with measured delete regret",
    "legal_hold_count": "datasets under legal hold",
    "unassessed_count": "datasets with no future-value assessment",
    "silo_decision_count": "datasets decided in a storage silo",
}

QUANTITY_BASES = dict(CLAIM_LABELS)

PRIOR_ART_REGISTRY = [
    {"name": "Seagate 2026 State of Data Value report",
     "owns": "survey of deletion regret, cost-driven retention "
             "cuts, silo decisions, future-value assessment rates",
     "used_here": "credited anchor only; no survey figure enters "
                  "the math"},
    {"name": "retention compliance calculators",
     "owns": "schedule coverage and over-retention scoring",
     "used_here": "not used"},
    {"name": "stochastic retention-policy models",
     "owns": "multi-period retention policy optimisation",
     "used_here": "not used"},
    {"name": "quasi-option value / expected value of perfect "
             "information",
     "owns": "decision theory for irreversible choices",
     "used_here": "credited concept only"},
    {"name": "AI data tiering and placement products",
     "owns": "moving data between storage tiers",
     "used_here": "not used"},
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


def _check_positive(label, value):
    value = _check_number(label, value)
    if value <= 0:
        raise ValueError("%s must be positive" % label)
    return value


def _check_optional_positive(label, value):
    if value is None:
        return None
    return _check_positive(label, value)


def _check_optional_nonnegative(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0:
        raise ValueError("%s must not be negative" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    return _check_bool(label, value)


def _check_optional_fraction(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0 or value > 1:
        raise ValueError("%s must be between 0 and 1" % label)
    return value


def _normalise_key(value):
    return str(value).strip().lower().replace(" ", "_").replace("-", "_")


class DatasetRow(object):
    """One supplied dataset row. See module docstring for bases."""

    _FIELDS = (
        "dataset_id", "storage_cost_per_year", "archive_cost_per_year",
        "need_probability", "loss_if_needed", "restore_cost",
        "delay_loss", "size_tb", "age_years", "retention_floor_years",
        "legal_hold", "archive_breaks_hold", "future_value_assessed",
        "decision_maker", "co_signed_by_business", "regenerable",
        "regeneration_cost", "proposed_action",
    )

    def __init__(self, dataset_id, storage_cost_per_year,
                 archive_cost_per_year=None, need_probability=None,
                 loss_if_needed=None, restore_cost=None,
                 delay_loss=None, size_tb=None, age_years=None,
                 retention_floor_years=None, legal_hold=False,
                 archive_breaks_hold=False,
                 future_value_assessed=False, decision_maker=None,
                 co_signed_by_business=False, regenerable=False,
                 regeneration_cost=None, proposed_action=None):
        self.dataset_id = _check_id("dataset_id", dataset_id)
        self.storage_cost_per_year = _check_positive(
            "storage_cost_per_year", storage_cost_per_year)
        self.archive_cost_per_year = _check_optional_nonnegative(
            "archive_cost_per_year", archive_cost_per_year)
        self.need_probability = _check_optional_fraction(
            "need_probability", need_probability)
        self.loss_if_needed = _check_optional_nonnegative(
            "loss_if_needed", loss_if_needed)
        self.restore_cost = _check_optional_nonnegative(
            "restore_cost", restore_cost)
        self.delay_loss = _check_optional_nonnegative(
            "delay_loss", delay_loss)
        self.size_tb = _check_optional_positive("size_tb", size_tb)
        self.age_years = _check_optional_nonnegative(
            "age_years", age_years)
        self.retention_floor_years = _check_optional_nonnegative(
            "retention_floor_years", retention_floor_years)
        self.legal_hold = _check_bool("legal_hold", legal_hold)
        self.archive_breaks_hold = _check_bool(
            "archive_breaks_hold", archive_breaks_hold)
        self.future_value_assessed = _check_bool(
            "future_value_assessed", future_value_assessed)
        if decision_maker is not None:
            decision_maker = _normalise_key(
                _check_id("decision_maker", decision_maker))
        self.decision_maker = decision_maker
        self.co_signed_by_business = _check_bool(
            "co_signed_by_business", co_signed_by_business)
        self.regenerable = _check_bool("regenerable", regenerable)
        self.regeneration_cost = _check_optional_nonnegative(
            "regeneration_cost", regeneration_cost)
        if self.regeneration_cost is not None and not self.regenerable:
            raise ValueError(
                "regeneration_cost supplied for a dataset marked "
                "not regenerable")
        if proposed_action is not None:
            proposed_action = _normalise_key(
                _check_id("proposed_action", proposed_action))
            if proposed_action not in ("keep", "delete", "archive"):
                raise ValueError(
                    "proposed_action must be keep, delete, or archive")
        self.proposed_action = proposed_action

    def to_dict(self):
        return dict((field, getattr(self, field))
                    for field in self._FIELDS)


_ALIASES = {
    "id": "dataset_id", "name": "dataset_id",
    "storage_cost": "storage_cost_per_year",
    "archive_cost": "archive_cost_per_year",
    "p_need": "need_probability",
    "probability_needed": "need_probability",
    "loss": "loss_if_needed",
    "assessed": "future_value_assessed",
    "action": "proposed_action",
}


def _apply_aliases(row, aliases):
    out = {}
    for key, value in row.items():
        out[aliases.get(key, key)] = value
    return out


def _as_dataset(row):
    if isinstance(row, DatasetRow):
        return row
    if isinstance(row, dict):
        values = _apply_aliases(row, _ALIASES)
        unknown = set(values) - set(DatasetRow._FIELDS)
        if unknown:
            raise ValueError("unknown dataset fields: %s"
                             % ", ".join(sorted(unknown)))
        return DatasetRow(**values)
    raise ValueError("dataset row must be a DatasetRow or dict")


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
        return _check_id(label + " dataset_id", claim)
    if isinstance(claim, dict):
        values = _apply_aliases(claim, _ALIASES)
        if set(values) != {"dataset_id"}:
            raise ValueError("%s claim must name only dataset_id"
                             % label)
        return _check_id(label + " dataset_id", values["dataset_id"])
    if isinstance(claim, (list, tuple)) and len(claim) == 1:
        return _check_id(label + " dataset_id", claim[0])
    raise ValueError("%s claim is malformed" % label)


def _check_id_claims(value, label):
    return [_id_claim(claim, label)
            for claim in _claim_list(value, label)]


def _check_net_saving_claims(value):
    claims = []
    for claim in _claim_list(value, "claims_net_saving"):
        if isinstance(claim, dict):
            values = dict(claim)
            if "id" in values:
                values["dataset_id"] = values.pop("id")
            allowed = {"dataset_id", "annual_net_saving", "action"}
            if not set(values) <= allowed or \
                    "dataset_id" not in values or \
                    "annual_net_saving" not in values:
                raise ValueError("claims_net_saving claim is malformed")
            dataset_id = values["dataset_id"]
            amount = values["annual_net_saving"]
            action = values.get("action", "delete")
        elif isinstance(claim, (list, tuple)) and len(claim) in (2, 3):
            dataset_id, amount = claim[0], claim[1]
            action = claim[2] if len(claim) == 3 else "delete"
        else:
            raise ValueError("claims_net_saving claim is malformed")
        action = _normalise_key(_check_id("claim action", action))
        if action not in ("delete", "archive"):
            raise ValueError("claim action must be delete or archive")
        claims.append({
            "dataset_id": _check_id("claim dataset_id", dataset_id),
            "annual_net_saving": _check_number(
                "annual_net_saving", amount),
            "action": action,
        })
    return claims


class SummaryRow(object):
    """Headline claims presented with a case."""

    def __init__(self, claimed_value=None, claimed_label=None,
                 claims_delete_safe=None, claims_archive_better=None,
                 claims_net_saving=None):
        self.claimed_value = _check_optional_number(
            "claimed_value", claimed_value)
        if claimed_label is not None:
            claimed_label = _normalise_key(
                _check_id("claimed_label", claimed_label))
        self.claimed_label = claimed_label
        if (self.claimed_value is None) != (self.claimed_label is None):
            raise ValueError(
                "claimed_value and claimed_label must come together")
        self.claims_delete_safe = _check_id_claims(
            claims_delete_safe, "claims_delete_safe")
        self.claims_archive_better = _check_id_claims(
            claims_archive_better, "claims_archive_better")
        self.claims_net_saving = _check_net_saving_claims(
            claims_net_saving)


def _as_summary(row):
    if row is None:
        return SummaryRow()
    if isinstance(row, SummaryRow):
        return row
    if isinstance(row, dict):
        return SummaryRow(**row)
    raise ValueError("summary must be a SummaryRow or dict")


class DeletionRegretRun(object):
    """One case: dataset rows, a horizon, and headline claims."""

    def __init__(self, datasets=None, horizon_years=3.0, summary=None,
                 name=None, **claims):
        self.name = name
        self.horizon_years = _check_positive(
            "horizon_years", horizon_years)
        self.datasets = [_as_dataset(row) for row in (datasets or [])]
        seen = set()
        for row in self.datasets:
            if row.dataset_id in seen:
                raise ValueError("duplicate dataset_id: %s"
                                 % row.dataset_id)
            seen.add(row.dataset_id)
        if claims:
            if summary is not None:
                raise ValueError(
                    "pass claims either in summary or as keywords")
            summary = claims
        self.summary = _as_summary(summary)


def _run_from_dict(row):
    values = dict(row)
    name = values.pop("name", None)
    datasets = values.pop("datasets", None)
    horizon = values.pop("horizon_years", 3.0)
    summary = values.pop("summary", None)
    if values and summary is not None:
        raise ValueError("pass claims either in summary or as keys")
    if values:
        summary = values
    return DeletionRegretRun(datasets=datasets, horizon_years=horizon,
                             summary=summary, name=name)


def _as_run(run, name=None):
    if isinstance(run, DeletionRegretRun):
        if name is not None:
            run.name = name
        return run
    if isinstance(run, dict):
        result = _run_from_dict(run)
        if name is not None:
            result.name = name
        return result
    raise ValueError("run must be a DeletionRegretRun or dict")


def _effective_loss(row):
    if row.loss_if_needed is None:
        return None, False
    if row.regenerable and row.regeneration_cost is not None and \
            row.regeneration_cost < row.loss_if_needed:
        return row.regeneration_cost, True
    return row.loss_if_needed, False


def _is_silo(row):
    return row.decision_maker in SILO_DECISION_MAKERS and \
        not row.co_signed_by_business


def _below_floor(row):
    return row.retention_floor_years is not None and \
        row.age_years is not None and \
        row.age_years < row.retention_floor_years


def _dataset_stats(row, horizon):
    keep_cost = row.storage_cost_per_year * horizon
    delete_saving = keep_cost
    effective_loss, loss_capped = _effective_loss(row)
    p = row.need_probability
    if p is not None and effective_loss is not None:
        expected_regret_delete = p * effective_loss
        net_delete = delete_saving - expected_regret_delete
    else:
        expected_regret_delete = None
        net_delete = None
    if effective_loss:
        break_even = delete_saving / effective_loss
    else:
        break_even = None
    if p:
        max_loss = delete_saving / p
    else:
        max_loss = None
    regret_ratio = None
    if expected_regret_delete is not None and delete_saving:
        regret_ratio = expected_regret_delete / delete_saving
    archive_cost = None
    archive_saving = None
    archive_loss = None
    expected_regret_archive = None
    net_archive = None
    crossover = None
    if row.archive_cost_per_year is not None:
        archive_cost = row.archive_cost_per_year * horizon
        archive_saving = keep_cost - archive_cost
    if row.restore_cost is not None and row.delay_loss is not None:
        archive_loss = row.restore_cost + row.delay_loss
    if archive_saving is not None and archive_loss is not None \
            and p is not None:
        expected_regret_archive = p * archive_loss
        net_archive = archive_saving - expected_regret_archive
    if archive_cost is not None and effective_loss is not None \
            and archive_loss is not None \
            and effective_loss > archive_loss:
        crossover = archive_cost / (effective_loss - archive_loss)
    frontier = []
    for prob in FRONTIER_PROBABILITIES:
        if effective_loss is None:
            frontier.append({"need_probability": prob,
                             "net_delete": None})
        else:
            frontier.append({
                "need_probability": prob,
                "net_delete": delete_saving - prob * effective_loss,
            })
    nets = {"keep": 0.0}
    if net_delete is not None:
        nets["delete"] = net_delete
    if net_archive is not None:
        nets["archive"] = net_archive
    best_action = max(nets, key=lambda key: nets[key])
    return {
        "dataset_id": row.dataset_id,
        "storage_cost_per_year": row.storage_cost_per_year,
        "archive_cost_per_year": row.archive_cost_per_year,
        "need_probability": p,
        "loss_if_needed": row.loss_if_needed,
        "effective_loss": effective_loss,
        "loss_capped_by_regeneration": loss_capped,
        "archive_loss_if_needed": archive_loss,
        "keep_cost": keep_cost,
        "delete_saving": delete_saving,
        "expected_regret_delete": expected_regret_delete,
        "net_delete": net_delete,
        "annual_net_delete": (net_delete / horizon
                              if net_delete is not None else None),
        "break_even_need_probability": break_even,
        "max_loss_delete_can_absorb": max_loss,
        "regret_ratio": regret_ratio,
        "archive_cost": archive_cost,
        "archive_saving": archive_saving,
        "expected_regret_archive": expected_regret_archive,
        "net_archive": net_archive,
        "annual_net_archive": (net_archive / horizon
                               if net_archive is not None else None),
        "archive_crossover_probability": crossover,
        "frontier": frontier,
        "best_action_on_supplied_numbers": best_action,
        "legal_hold": row.legal_hold,
        "below_retention_floor": _below_floor(row),
        "future_value_assessed": row.future_value_assessed,
        "decision_maker": row.decision_maker,
        "silo_decision": _is_silo(row),
        "proposed_action": row.proposed_action,
    }


def _total(stats, key):
    values = [row[key] for row in stats]
    if not values or any(value is None for value in values):
        return None
    return sum(values)


def _measured_subtotal(stats, key):
    values = [row[key] for row in stats if row[key] is not None]
    return sum(values) if values else None


def _case_stats(run):
    datasets = [_dataset_stats(row, run.horizon_years)
                for row in run.datasets]
    stats = {
        "horizon_years": run.horizon_years,
        "datasets": datasets,
        "total_datasets": len(datasets),
        "measured_delete_count": sum(
            1 for row in datasets if row["net_delete"] is not None),
        "measured_archive_count": sum(
            1 for row in datasets if row["net_archive"] is not None),
        "legal_hold_count": sum(
            1 for row in datasets if row["legal_hold"]),
        "unassessed_count": sum(
            1 for row in datasets
            if not row["future_value_assessed"]),
        "silo_decision_count": sum(
            1 for row in datasets if row["silo_decision"]),
        "below_retention_floor_count": sum(
            1 for row in datasets if row["below_retention_floor"]),
        "negative_net_delete_count": sum(
            1 for row in datasets
            if row["net_delete"] is not None and row["net_delete"] <= 0),
        "archive_beats_delete_count": sum(
            1 for row in datasets
            if row["net_archive"] is not None
            and row["net_delete"] is not None
            and row["net_archive"] > row["net_delete"]),
    }
    for key in ("keep_cost", "delete_saving",
                "expected_regret_delete", "net_delete",
                "archive_saving", "expected_regret_archive",
                "net_archive"):
        stats["total_" + key] = _total(datasets, key)
        stats["total_" + key + "_measured"] = _measured_subtotal(
            datasets, key)
    return stats


def _fmt(value):
    if value is None:
        return "unmeasured"
    return "%.4g" % value


def _matches(claimed, value):
    if value is None:
        return False
    gap = abs(claimed - value)
    return gap <= max(MAX_CLAIM_GAP, MAX_CLAIM_REL_GAP * abs(value))


def _structural_findings(run, stats, blocks, reviews):
    if not stats["datasets"]:
        reviews.append("empty_case: no dataset rows supplied")
        return
    rows = dict((row.dataset_id, row) for row in run.datasets)
    for entry in stats["datasets"]:
        row = rows[entry["dataset_id"]]
        action = row.proposed_action
        if action not in ("delete", "archive"):
            continue
        name = entry["dataset_id"]
        if action == "delete" and row.legal_hold:
            blocks.append(
                "proposed_delete_legal_hold:%s is under legal hold"
                % name)
        if action == "archive" and row.legal_hold \
                and row.archive_breaks_hold:
            blocks.append(
                "proposed_archive_breaks_hold:%s archive move "
                "breaks legal hold access" % name)
        if action == "delete" and entry["below_retention_floor"]:
            blocks.append(
                "proposed_delete_below_retention_floor:%s age %s "
                "below floor %s" % (name, _fmt(row.age_years),
                                    _fmt(row.retention_floor_years)))
        net = entry["net_delete"] if action == "delete" \
            else entry["net_archive"]
        if net is None:
            reviews.append(
                "proposed_%s_unmeasured:%s regret is unmeasured"
                % (action, name))
        elif net <= 0:
            blocks.append(
                "proposed_%s_negative_net:%s net %s over the horizon"
                % (action, name, _fmt(net)))
        if not row.future_value_assessed:
            reviews.append(
                "proposed_%s_unassessed:%s no future-value "
                "assessment recorded" % (action, name))
        if entry["silo_decision"]:
            reviews.append(
                "proposed_%s_silo_decision:%s decided by %s with "
                "no business co-sign"
                % (action, name, row.decision_maker))
        if row.decision_maker is None:
            reviews.append(
                "proposed_%s_decision_maker_unstated:%s"
                % (action, name))
        if action == "archive" \
                and row.archive_cost_per_year is not None \
                and row.archive_cost_per_year >= \
                row.storage_cost_per_year:
            reviews.append(
                "archive_not_cheaper:%s archive cost %s per year "
                "is not below storage cost %s"
                % (name, _fmt(row.archive_cost_per_year),
                   _fmt(row.storage_cost_per_year)))


def _lookup(stats):
    return dict((row["dataset_id"], row) for row in stats["datasets"])


def _delete_safe_findings(run, stats, blocks):
    entries = _lookup(stats)
    rows = dict((row.dataset_id, row) for row in run.datasets)
    for dataset_id in run.summary.claims_delete_safe:
        entry = entries.get(dataset_id)
        if entry is None:
            blocks.append(
                "delete_safe_unknown_dataset:%s was not supplied"
                % dataset_id)
            continue
        row = rows[dataset_id]
        if row.legal_hold:
            blocks.append(
                "delete_safe_legal_hold:%s is under legal hold"
                % dataset_id)
        if entry["below_retention_floor"]:
            blocks.append(
                "delete_safe_below_retention_floor:%s age %s below "
                "floor %s" % (dataset_id, _fmt(row.age_years),
                              _fmt(row.retention_floor_years)))
        if entry["net_delete"] is None:
            blocks.append(
                "delete_safe_unmeasured:%s need probability or loss "
                "not supplied" % dataset_id)
        elif entry["net_delete"] <= 0:
            blocks.append(
                "delete_safe_negative_net:%s expected regret %s "
                "meets or exceeds saving %s"
                % (dataset_id, _fmt(entry["expected_regret_delete"]),
                   _fmt(entry["delete_saving"])))
        if not row.future_value_assessed:
            blocks.append(
                "delete_safe_unassessed:%s no future-value "
                "assessment recorded" % dataset_id)
        if entry["silo_decision"]:
            blocks.append(
                "delete_safe_silo_decision:%s decided by %s with "
                "no business co-sign"
                % (dataset_id, row.decision_maker))


def _archive_better_findings(run, stats, blocks):
    entries = _lookup(stats)
    rows = dict((row.dataset_id, row) for row in run.datasets)
    for dataset_id in run.summary.claims_archive_better:
        entry = entries.get(dataset_id)
        if entry is None:
            blocks.append(
                "archive_better_unknown_dataset:%s was not supplied"
                % dataset_id)
            continue
        row = rows[dataset_id]
        if row.legal_hold and row.archive_breaks_hold:
            blocks.append(
                "archive_better_breaks_hold:%s archive move breaks "
                "legal hold access" % dataset_id)
        if entry["net_archive"] is None:
            blocks.append(
                "archive_better_unmeasured:%s archive cost, restore "
                "path, or need probability not supplied" % dataset_id)
            continue
        if entry["net_archive"] <= 0:
            blocks.append(
                "archive_better_negative_net:%s net archive %s does "
                "not beat keeping" % (dataset_id,
                                      _fmt(entry["net_archive"])))
        if entry["net_delete"] is not None and \
                entry["net_archive"] <= entry["net_delete"]:
            blocks.append(
                "archive_better_contradicted:%s net archive %s does "
                "not beat net delete %s"
                % (dataset_id, _fmt(entry["net_archive"]),
                   _fmt(entry["net_delete"])))


def _net_saving_findings(run, stats, blocks):
    entries = _lookup(stats)
    for claim in run.summary.claims_net_saving:
        dataset_id = claim["dataset_id"]
        entry = entries.get(dataset_id)
        if entry is None:
            blocks.append(
                "net_saving_unknown_dataset:%s was not supplied"
                % dataset_id)
            continue
        key = "annual_net_" + claim["action"]
        value = entry[key]
        claimed = claim["annual_net_saving"]
        if value is None:
            blocks.append(
                "net_saving_unmeasured:%s %s net is unmeasured"
                % (dataset_id, claim["action"]))
        elif not _matches(claimed, value):
            gross_key = "storage_cost_per_year" \
                if claim["action"] == "delete" else None
            if gross_key and _matches(claimed, entry[gross_key]):
                blocks.append(
                    "net_saving_gross_claimed_as_net:%s claimed %s "
                    "per year is the gross storage saving; annual "
                    "net after expected regret is %s"
                    % (dataset_id, _fmt(claimed), _fmt(value)))
            else:
                blocks.append(
                    "net_saving_mismatch:%s claimed %s per year, "
                    "recomputed annual net %s is %s"
                    % (dataset_id, _fmt(claimed), claim["action"],
                       _fmt(value)))


def _value_claim_findings(run, stats, blocks):
    label = run.summary.claimed_label
    if label is None:
        return
    claimed = run.summary.claimed_value
    if label in GENERIC_LABELS:
        blocks.append(
            "generic_headline:%s names no recomputed quantity"
            % label)
        return
    if label not in CLAIM_LABELS:
        blocks.append(
            "headline_unknown_quantity:%s is not recomputed here"
            % label)
        return
    value = stats.get(label)
    if value is None:
        blocks.append(
            "headline_unmeasured:%s is unmeasured on the supplied "
            "rows" % label)
    elif not _matches(claimed, value):
        blocks.append(
            "headline_mismatch:%s claimed %s, recomputed %s"
            % (label, _fmt(claimed), _fmt(value)))


class DeletionRegretReceipt(object):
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
        return {"name": self.name, "verdict": self.verdict,
                "blocks": list(self.blocks),
                "reviews": list(self.reviews), "stats": self.stats}


def audit_deletion_regret(run, name=None):
    run = _as_run(run, name=name)
    stats = _case_stats(run)
    blocks = []
    reviews = []
    _structural_findings(run, stats, blocks, reviews)
    _delete_safe_findings(run, stats, blocks)
    _archive_better_findings(run, stats, blocks)
    _net_saving_findings(run, stats, blocks)
    _value_claim_findings(run, stats, blocks)
    return DeletionRegretReceipt(run, stats, blocks, reviews)


audit_run = audit_deletion_regret


def deletion_regret_breakdown(run):
    return audit_deletion_regret(run).stats


def summary(receipt):
    stats = receipt.stats
    return {
        "verdict": receipt.verdict,
        "total_datasets": stats["total_datasets"],
        "total_net_delete": stats["total_net_delete"],
        "total_net_archive": stats["total_net_archive"],
        "blocks": list(receipt.blocks),
        "reviews": list(receipt.reviews),
    }


def _dataset(**overrides):
    values = {"dataset_id": "ds-a", "storage_cost_per_year": 12000.0,
              "archive_cost_per_year": 1200.0,
              "need_probability": 0.10, "loss_if_needed": 100000.0,
              "restore_cost": 5000.0, "delay_loss": 10000.0,
              "future_value_assessed": True,
              "decision_maker": "joint",
              "proposed_action": "archive"}
    values.update(overrides)
    return DatasetRow(**values)


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, claims=None, datasets=None, horizon_years=3.0):
    return DeletionRegretRun(
        datasets=[_dataset()] if datasets is None else datasets,
        horizon_years=horizon_years,
        summary=claims if claims is not None else SummaryRow(),
        name=name)


def reference_scenarios():
    """Synthetic scenarios with round numbers.

    Default row over a 3-year horizon: keep cost 36000, delete
    saving 36000, expected regret 0.10 * 100000 = 10000, net
    delete 26000, break-even need probability 0.36, archive cost
    3600, archive saving 32400, expected archive regret
    0.10 * 15000 = 1500, net archive 30900, crossover
    3600 / 85000, about 0.04235.
    """
    return [
        _scenario("clean_archive_ready",
            claims=_claims(claims_archive_better=["ds-a"],
                claimed_value=30900.0,
                claimed_label="total_net_archive")),
        _scenario("delete_negative_net_block",
            datasets=[_dataset(need_probability=0.5,
                proposed_action="delete")],
            claims=_claims(claims_delete_safe=["ds-a"])),
        _scenario("delete_unmeasured_block",
            datasets=[_dataset(need_probability=None,
                proposed_action="delete")],
            claims=_claims(claims_delete_safe=["ds-a"])),
        _scenario("legal_hold_delete_block",
            datasets=[_dataset(legal_hold=True,
                proposed_action="delete")],
            claims=_claims(claims_delete_safe=["ds-a"])),
        _scenario("retention_floor_block",
            datasets=[_dataset(age_years=1.0,
                retention_floor_years=5.0,
                proposed_action="delete")],
            claims=_claims(claims_delete_safe=["ds-a"])),
        _scenario("unassessed_delete_block",
            datasets=[_dataset(future_value_assessed=False,
                proposed_action="delete")],
            claims=_claims(claims_delete_safe=["ds-a"])),
        _scenario("silo_decision_block",
            datasets=[_dataset(decision_maker="storage_admin",
                proposed_action="delete")],
            claims=_claims(claims_delete_safe=["ds-a"])),
        _scenario("net_saving_gross_claimed_as_net_block",
            claims=_claims(claims_net_saving=[["ds-a", 12000.0]])),
        _scenario("archive_better_contradicted_block",
            datasets=[_dataset(archive_cost_per_year=11000.0,
                restore_cost=40000.0, delay_loss=40000.0)],
            claims=_claims(claims_archive_better=["ds-a"])),
        _scenario("generic_headline_block",
            claims=_claims(claimed_value=30900.0,
                claimed_label="overall")),
        _scenario("unknown_dataset_block",
            claims=_claims(claims_delete_safe=["ghost"])),
        _scenario("proposed_delete_negative_net_block",
            datasets=[_dataset(need_probability=0.5,
                proposed_action="delete")]),
        _scenario("unmeasured_review_no_claim",
            datasets=[_dataset(need_probability=None,
                proposed_action="delete")]),
        _scenario("empty_case_review", datasets=[]),
        _scenario("regenerable_caps_loss_ready",
            datasets=[_dataset(need_probability=0.5,
                regenerable=True, regeneration_cost=20000.0,
                archive_cost_per_year=None, restore_cost=None,
                delay_loss=None, proposed_action="delete")],
            claims=_claims(claims_delete_safe=["ds-a"])),
    ]


reference_runs = reference_scenarios


def labeled_rows(date="2027-01-01"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying the verdict and the
    recomputed quantities the receipt computed. Synthetic
    throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_deletion_regret(run)
        stats = receipt.stats
        first = stats["datasets"][0] if stats["datasets"] else {}
        rows.append({"module": "deletion_regret_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_datasets": stats["total_datasets"],
            "total_net_delete": stats["total_net_delete"],
            "total_net_archive": stats["total_net_archive"],
            "net_delete": first.get("net_delete"),
            "net_archive": first.get("net_archive"),
            "break_even_need_probability":
                first.get("break_even_need_probability"),
            "archive_crossover_probability":
                first.get("archive_crossover_probability"),
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date})
    return rows
