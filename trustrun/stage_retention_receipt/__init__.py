"""Stage retention receipt.

Prior art, credited, not claimed. NVIDIA's
Nemotron-Cascade work (Cascade RL, project
page and paper verified on
research.nvidia.com on 2026-12-29) trains
domain by domain in sequence (multi-stage
SFT, then RLHF, instruction-following RL,
math RL, code RL, and software-engineering
RL) and reports that subsequent domain-wise
stages rarely degrade benchmark performance
attained in earlier domains and may even
improve it. The method, the models, and
every number in that work are NVIDIA's, not
claimed. The retention matrix itself is
also not claimed: continual-learning
research has long read a matrix whose rows
are training stages and whose columns are
tasks, with diagonal scores, backward
transfer, and per-task forgetting defined
over it (the GEM diagonal-baseline
convention for backward transfer is the
standard example). Measuring forgetting
after sequential training, and auditing it
in adapter-merge settings, both predate
this receipt.

The unclaimed slice built here is an
independent auditor receipt over a supplied
checkpoint-by-domain score matrix from
staged post-training. A vendor claim of the
form "later stages rarely degrade earlier
domains" is usually supported by final
scores, or by selected cells. Final scores
cannot sign that claim: a final average can
stay high while one earlier domain
collapses, a missing intermediate cell can
hide exactly the stage where a domain fell,
a benchmark version or slice swap can move
a score without the model changing, and a
drop inside sampling noise is not
degradation while a drop far outside it is.
This receipt reads the whole matrix. For
each domain it reports the diagonal score
(the stage where that domain was trained,
supplied by the operator), the peak score
from its diagonal stage up to before the
final stage, the final score,
forgetting as the positive part of peak
minus final, the retention ratio, and the
sampling-noise scale of the peak-to-final
difference where sample sizes are supplied.
Across domains it reports backward transfer
(final minus diagonal), mean and worst
forgetting on separate denominators, the
share of measured adjacent stage pairs that
degraded past a tolerance, the worst single
adjacent drop with the stage that caused
it, matrix coverage with every missing cell
named, and final-average masking, where a
high final average sits over a collapsed
domain. Benchmark version and slice must
stay fixed within a domain across stages,
or the cells are not comparable and the
receipt blocks instead of signing a
retention number over two different tests.
Claimed quantities are checked against the
measured ones, qualitative claims
(no_degradation, rarely_degrade) are
checked against the measured worst
forgetting and degradation share, and a
headline labelled retention that matches
the final average instead of the retention
ratio blocks by name.

Definitions, stated plainly. Each cell is
one checkpoint stage measured on one domain
benchmark slice: a score between 0 and 1,
or None when that cell was not measured,
plus the sample size and the benchmark
version and slice identifiers where
supplied. A cell absent from the input is
missing in exactly the same way as a cell
supplied with score None; both are counted
and named, never scored as zero and never
interpolated. Undefined quantities are
None, never zero: with no final cell for a
domain its forgetting does not exist, and
the full final average does not exist while
any domain lacks a final cell, though the
average over measured final cells is
reported under its own name. Peak is taken
from the diagonal stage (or from the first
stage when no diagonal is supplied) up to
before the final stage, so a domain whose
best score is its final score has no
forgetting by construction, pre-training
baseline scores never count as retained
competence, and a domain trained at the
final stage contributes its diagonal but
no retention or backward-transfer
evidence. Peak
selection inflates forgetting under noise,
so where sample sizes allow it the receipt
reports whether the worst forgetting clears
twice its sampling-noise scale; that flag
is a floor check, not a bias correction.

Scope: a deterministic audit over supplied
scores. It trains nothing, runs no model,
and downloads no checkpoint; scores,
sample sizes, versions, stage order, and
claims are supplied by whoever ran the
training. Thresholds are auditor bars set
here, not findings from the credited work.
The reference runs are deterministic
synthetic matrices with round scores,
labelled synthetic, modelling the shapes
(a clean cascade, catastrophic forgetting,
a final average masking a collapse, missing
intermediate cells, a missing final cell, a
benchmark version swap, an inflated
no-degradation claim, a small noisy matrix)
so the receipt logic can be tested. They
are not measurements of any model.
"""

import math

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited work. Scores are rates
# between 0 and 1, so bars are in score
# points: three points of forgetting is a
# review, ten points in one domain is a
# collapse no average papers over.
MIN_STAGES = 3
MIN_DOMAINS = 3
MAX_WORST_FORGETTING_REVIEW = 0.03
MAX_WORST_FORGETTING_BLOCK = 0.10
MAX_MEAN_FORGETTING_REVIEW = 0.02
MAX_MEAN_FORGETTING_BLOCK = 0.05
MIN_BACKWARD_TRANSFER_REVIEW = -0.02
MIN_BACKWARD_TRANSFER_BLOCK = -0.05
# An adjacent stage pair counts as degraded
# when the later stage scores more than this
# below the earlier one in the same domain.
DEGRADATION_TOLERANCE = 0.02
MAX_ADJACENT_DROP_REVIEW = 0.05
MAX_ADJACENT_DROP_BLOCK = 0.10
MAX_DEGRADATION_SHARE_REVIEW = 0.25
# "Rarely degrade" is signed only when
# degraded pairs are at most a tenth of
# measured adjacent pairs and no domain
# forgot more than the review bar.
MAX_RARELY_DEGRADE_SHARE = 0.10
# Sample sizes below this leave score noise
# wider than the degradation tolerance: at
# n=100 a rate near one half carries a
# standard error of five points.
MIN_SAMPLE_SIZE = 100
# A claimed quantity may differ from the
# measured one by rounding, not substance.
MAX_CLAIM_GAP = 0.02
# Final-average masking needs both a high
# final average and a collapsed domain; a
# wide spread alone is not a failure, since
# domains differ in difficulty.
MASKING_FINAL_AVERAGE = 0.80

CLAIM_KEYS = (
    "final_average",
    "diagonal_average",
    "backward_transfer",
    "mean_forgetting",
    "worst_forgetting",
    "mean_retention_ratio",
    "degradation_share",
    "coverage_rate",
    "no_degradation",
    "rarely_degrade",
    "headline",
    "headline_label",
)
# Headline labels, normalised, mapped to the
# quantity each label promises. Retention
# promises the retention ratio, not the
# final average; a high final average over a
# collapsed domain is the conflation this
# receipt exists to catch.
HEADLINE_LABELS = {
    "retention": "mean_retention_ratio",
    "retention_rate": "mean_retention_ratio",
    "retained": "mean_retention_ratio",
    "final_average": "final_average",
    "average_score": "final_average",
    "average": "final_average",
    "backward_transfer": "backward_transfer",
    "mean_forgetting": "mean_forgetting",
    "forgetting": "mean_forgetting",
    "worst_forgetting": "worst_forgetting",
    "coverage": "coverage_rate",
    "coverage_rate": "coverage_rate",
}
_RATE_QUANTITIES = (
    "final_average",
    "diagonal_average",
    "mean_retention_ratio",
    "coverage_rate",
)

PRIOR_ART_REGISTRY = (
    {
        "name": "Nemotron-Cascade (Cascade RL)",
        "source": (
            "NVIDIA Nemotron project page and "
            "paper, verified on "
            "research.nvidia.com 2026-12-29"),
        "date": "2025-12",
        "owns": (
            "cascaded domain-wise RL (SFT, "
            "RLHF, instruction-following, "
            "math, code, software-engineering "
            "stages) and the report that later "
            "stages rarely degrade earlier-"
            "domain benchmark performance"),
        "not_claimed": (
            "the training method, the models, "
            "and every number in that work; "
            "the rarely-degrade claim is the "
            "shape this receipt audits, not a "
            "finding repeated here"),
    },
    {
        "name": "continual-learning retention matrix",
        "source": (
            "standard continual-learning "
            "evaluation practice, including "
            "the GEM diagonal-baseline "
            "backward-transfer convention"),
        "date": "pre-2026",
        "owns": (
            "the stage-by-task score matrix, "
            "diagonal scores, backward "
            "transfer, and per-task forgetting "
            "definitions"),
        "not_claimed": (
            "the matrix and those metric "
            "definitions; this receipt adds "
            "coverage, comparability, noise, "
            "masking, and claim checks over "
            "the matrix for staged "
            "post-training claims"),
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


def _check_score(label, value):
    if value is None:
        return None
    value = _check_number(label, value)
    if value < 0.0 or value > 1.0:
        raise ValueError(
            "%s must be between 0 and 1" % label)
    return value


def _check_index(label, value):
    if isinstance(value, bool) or not isinstance(
            value, int):
        raise ValueError(
            "%s must be an integer" % label)
    if value < 0:
        raise ValueError(
            "%s must be at least 0" % label)
    return value


def _check_sample_size(label, value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(
            value, int):
        raise ValueError(
            "%s must be an integer or None" % label)
    if value <= 0:
        raise ValueError(
            "%s must be positive" % label)
    return value


class RetentionCell(object):
    """One stage measured on one domain.

    score is None when the cell was not
    measured. sample_size, benchmark_version,
    and slice_id are None when not supplied;
    missing sample sizes leave noise unknown
    and missing versions leave comparability
    unproven, both reported, neither assumed.
    """

    def __init__(self, stage_id, stage_index,
                 domain_id, score=None,
                 sample_size=None,
                 benchmark_version=None,
                 slice_id=None):
        self.stage_id = _check_id(
            "stage_id", stage_id)
        self.stage_index = _check_index(
            "stage_index", stage_index)
        self.domain_id = _check_id(
            "domain_id", domain_id)
        label = "stage %s domain %s" % (
            stage_id, domain_id)
        self.score = _check_score(
            label + " score", score)
        self.sample_size = _check_sample_size(
            label + " sample_size", sample_size)
        self.benchmark_version = (
            _check_optional_id(
                label + " benchmark_version",
                benchmark_version))
        self.slice_id = _check_optional_id(
            label + " slice_id", slice_id)
        if self.score is None and (
                self.sample_size is not None):
            raise ValueError(
                "%s: sample_size without a score "
                "is incoherent" % label)


def _as_cell(cell):
    if isinstance(cell, RetentionCell):
        return cell
    if isinstance(cell, dict):
        allowed = (
            "stage_id", "stage_index",
            "domain_id", "score", "sample_size",
            "benchmark_version", "slice_id")
        unknown = sorted(set(cell) - set(allowed))
        if unknown:
            raise ValueError(
                "unknown cell fields: %s"
                % ", ".join(unknown))
        return RetentionCell(**cell)
    raise ValueError(
        "cell must be a RetentionCell or dict")


def _as_claimed(claimed):
    if claimed is None:
        return {}
    if not isinstance(claimed, dict):
        raise ValueError("claimed must be a dict")
    unknown = sorted(set(claimed) - set(CLAIM_KEYS))
    if unknown:
        raise ValueError(
            "unknown claimed fields: %s"
            % ", ".join(unknown))
    out = {}
    for key in sorted(claimed):
        value = claimed[key]
        if key in ("no_degradation",
                   "rarely_degrade"):
            if not isinstance(value, bool):
                raise ValueError(
                    "claimed %s must be a bool"
                    % key)
            out[key] = value
        elif key == "headline_label":
            out[key] = _check_id(
                "claimed headline_label", value)
        elif key == "backward_transfer":
            value = _check_number(
                "claimed backward_transfer", value)
            if value < -1.0 or value > 1.0:
                raise ValueError(
                    "claimed backward_transfer "
                    "must be between -1 and 1")
            out[key] = value
        elif key == "mean_retention_ratio":
            value = _check_number(
                "claimed mean_retention_ratio",
                value)
            if value < 0.0:
                raise ValueError(
                    "claimed mean_retention_ratio "
                    "must be at least 0")
            out[key] = value
        else:
            out[key] = _check_score(
                "claimed " + key, value)
            if out[key] is None:
                raise ValueError(
                    "claimed %s must be a number"
                    % key)
    if "headline" in out and (
            "headline_label" not in out):
        raise ValueError(
            "claimed headline needs a "
            "headline_label: an unlabelled "
            "number cannot be checked for "
            "conflation")
    if "headline_label" in out:
        label = out["headline_label"].strip(
            ).lower().replace(" ", "_").replace(
                "-", "_")
        if label not in HEADLINE_LABELS:
            raise ValueError(
                "unknown headline_label %s; known "
                "labels: %s"
                % (out["headline_label"],
                   ", ".join(sorted(
                       HEADLINE_LABELS))))
        out["headline_label"] = label
    return out


class StageRetentionRun(object):
    """One staged-training matrix to audit.

    trained_at maps each domain to the stage
    index where that domain was trained (its
    diagonal). Domains missing from the map
    have no diagonal and contribute no
    backward-transfer evidence; the map is
    never guessed from evaluation order,
    because a domain can be evaluated long
    before it is trained.
    """

    def __init__(self, name, cells, claimed=None,
                 trained_at=None, synthetic=False):
        self.name = _check_id("name", name)
        if not isinstance(synthetic, bool):
            raise ValueError(
                "synthetic must be a bool")
        self.synthetic = synthetic
        self.cells = [_as_cell(c) for c in cells]
        if not self.cells:
            raise ValueError(
                "cells must not be empty")
        seen = set()
        stage_index_by_id = {}
        stage_id_by_index = {}
        for cell in self.cells:
            key = (cell.stage_id, cell.domain_id)
            if key in seen:
                raise ValueError(
                    "duplicate cell for stage %s "
                    "domain %s" % key)
            seen.add(key)
            prior = stage_index_by_id.get(
                cell.stage_id)
            if prior is not None and (
                    prior != cell.stage_index):
                raise ValueError(
                    "stage %s has two indices: "
                    "%d and %d"
                    % (cell.stage_id, prior,
                       cell.stage_index))
            stage_index_by_id[cell.stage_id] = (
                cell.stage_index)
            prior_id = stage_id_by_index.get(
                cell.stage_index)
            if prior_id is not None and (
                    prior_id != cell.stage_id):
                raise ValueError(
                    "stage index %d has two "
                    "stages: %s and %s"
                    % (cell.stage_index, prior_id,
                       cell.stage_id))
            stage_id_by_index[cell.stage_index] = (
                cell.stage_id)
        domains = set(
            c.domain_id for c in self.cells)
        self.trained_at = {}
        if trained_at is not None:
            if not isinstance(trained_at, dict):
                raise ValueError(
                    "trained_at must be a dict")
            for domain in sorted(trained_at):
                _check_id("trained_at domain",
                          domain)
                if domain not in domains:
                    raise ValueError(
                        "trained_at domain %s has "
                        "no cells" % domain)
                self.trained_at[domain] = (
                    _check_index(
                        "trained_at[%s]" % domain,
                        trained_at[domain]))
        self.claimed = _as_claimed(claimed)


def _as_run(run):
    if isinstance(run, StageRetentionRun):
        return run
    if isinstance(run, dict):
        allowed = ("name", "cells", "claimed",
                   "trained_at", "synthetic")
        unknown = sorted(set(run) - set(allowed))
        if unknown:
            raise ValueError(
                "unknown run fields: %s"
                % ", ".join(unknown))
        return StageRetentionRun(**run)
    raise ValueError(
        "run must be a StageRetentionRun or dict")


def _mean(values):
    values = list(values)
    if not values:
        return None
    return sum(values) / float(len(values))


def _stats(run):
    stages = {}
    for cell in run.cells:
        stages[cell.stage_index] = cell.stage_id
    stage_indices = sorted(stages)
    domains = sorted(set(
        c.domain_id for c in run.cells))
    by_key = {}
    for cell in run.cells:
        by_key[(cell.stage_index,
                cell.domain_id)] = cell
    final_index = stage_indices[-1]

    missing = []
    measured = 0
    for index in stage_indices:
        for domain in domains:
            cell = by_key.get((index, domain))
            if cell is None or cell.score is None:
                missing.append({
                    "stage_id": stages[index],
                    "stage_index": index,
                    "domain_id": domain,
                })
            else:
                measured += 1
    expected = len(stage_indices) * len(domains)

    per_domain = {}
    for domain in domains:
        scores = {}
        for index in stage_indices:
            cell = by_key.get((index, domain))
            scores[stages[index]] = (
                None if cell is None
                else cell.score)
        final_cell = by_key.get(
            (final_index, domain))
        final_score = (
            None if final_cell is None
            else final_cell.score)
        diagonal_index = run.trained_at.get(domain)
        diagonal_cell = (
            None if diagonal_index is None
            else by_key.get(
                (diagonal_index, domain)))
        diagonal_score = (
            None if diagonal_cell is None
            else diagonal_cell.score)
        peak_score = None
        peak_index = None
        for index in stage_indices:
            if index >= final_index:
                continue
            if diagonal_index is not None and (
                    index < diagonal_index):
                continue
            cell = by_key.get((index, domain))
            if cell is None or cell.score is None:
                continue
            if peak_score is None or (
                    cell.score > peak_score):
                peak_score = cell.score
                peak_index = index
        forgetting_signed = None
        forgetting = None
        retention_ratio = None
        forgetting_se = None
        forgetting_established = None
        if peak_score is not None and (
                final_score is not None):
            forgetting_signed = (
                peak_score - final_score)
            forgetting = max(
                0.0, forgetting_signed)
            if peak_score > 0.0:
                retention_ratio = (
                    final_score / peak_score)
            peak_cell = by_key.get(
                (peak_index, domain))
            if (peak_cell is not None
                    and peak_cell.sample_size
                    and final_cell is not None
                    and final_cell.sample_size):
                forgetting_se = math.sqrt(
                    peak_score
                    * (1.0 - peak_score)
                    / peak_cell.sample_size
                    + final_score
                    * (1.0 - final_score)
                    / final_cell.sample_size)
                forgetting_established = (
                    forgetting
                    > 2.0 * forgetting_se)
        versions = sorted(set(
            c.benchmark_version
            for c in run.cells
            if c.domain_id == domain
            and c.benchmark_version is not None))
        slices = sorted(set(
            c.slice_id for c in run.cells
            if c.domain_id == domain
            and c.slice_id is not None))
        per_domain[domain] = {
            "domain_id": domain,
            "scores_by_stage": scores,
            "trained_at_index": diagonal_index,
            "diagonal_score": diagonal_score,
            "peak_score_before_final": peak_score,
            "peak_stage_id": (
                None if peak_index is None
                else stages[peak_index]),
            "peak_stage_index": peak_index,
            "final_score": final_score,
            "forgetting": forgetting,
            "forgetting_signed": (
                forgetting_signed),
            "retention_ratio": retention_ratio,
            "forgetting_se": forgetting_se,
            "forgetting_established": (
                forgetting_established),
            "backward_transfer": (
                None if diagonal_score is None
                or final_score is None
                or diagonal_index >= final_index
                else final_score - diagonal_score),
            "benchmark_versions": versions,
            "slice_ids": slices,
        }

    final_scores = [
        per_domain[d]["final_score"]
        for d in domains
        if per_domain[d]["final_score"]
        is not None]
    diagonal_scores = [
        per_domain[d]["diagonal_score"]
        for d in domains
        if per_domain[d]["diagonal_score"]
        is not None]
    forgettings = [
        per_domain[d]["forgetting"]
        for d in domains
        if per_domain[d]["forgetting"]
        is not None]
    worst_domain = None
    for domain in domains:
        value = per_domain[domain]["forgetting"]
        if value is None:
            continue
        if worst_domain is None or value > (
                per_domain[worst_domain][
                    "forgetting"]):
            worst_domain = domain
    transfers = [
        per_domain[d]["backward_transfer"]
        for d in domains
        if per_domain[d]["backward_transfer"]
        is not None]
    ratios = [
        per_domain[d]["retention_ratio"]
        for d in domains
        if per_domain[d]["retention_ratio"]
        is not None]

    adjacent_pairs = 0
    degraded_pairs = 0
    worst_drop = None
    for domain in domains:
        diagonal_index = run.trained_at.get(domain)
        for pos in range(len(stage_indices) - 1):
            if diagonal_index is not None and (
                    stage_indices[pos]
                    < diagonal_index):
                continue
            before = by_key.get(
                (stage_indices[pos], domain))
            after = by_key.get(
                (stage_indices[pos + 1], domain))
            if (before is None or after is None
                    or before.score is None
                    or after.score is None):
                continue
            adjacent_pairs += 1
            drop = before.score - after.score
            if drop > DEGRADATION_TOLERANCE:
                degraded_pairs += 1
            if worst_drop is None or drop > (
                    worst_drop["drop"]):
                worst_drop = {
                    "domain_id": domain,
                    "from_stage_id": (
                        stages[stage_indices[pos]]),
                    "to_stage_id": stages[
                        stage_indices[pos + 1]],
                    "from_score": before.score,
                    "to_score": after.score,
                    "drop": drop,
                }

    measured_cells = [
        c for c in run.cells if c.score is not None]
    sample_sizes = [
        c.sample_size for c in measured_cells
        if c.sample_size is not None]
    per_stage = {}
    for index in stage_indices:
        stage_scores = []
        for domain in domains:
            cell = by_key.get((index, domain))
            if cell is not None and (
                    cell.score is not None):
                stage_scores.append(cell.score)
        per_stage[stages[index]] = {
            "stage_id": stages[index],
            "stage_index": index,
            "measured_domains": len(stage_scores),
            "average_score": _mean(stage_scores),
        }

    return {
        "stages": [stages[i]
                   for i in stage_indices],
        "stage_indices": stage_indices,
        "domains": domains,
        "final_stage_id": stages[final_index],
        "final_stage_index": final_index,
        "expected_cells": expected,
        "measured_cells": measured,
        "missing_cells": missing,
        "coverage_rate": (
            measured / float(expected)
            if expected else None),
        "per_domain": per_domain,
        "per_stage": per_stage,
        "final_average_measured": _mean(
            final_scores),
        "final_average": (
            _mean(final_scores)
            if len(final_scores) == len(domains)
            else None),
        "final_domains_measured": len(
            final_scores),
        "diagonal_average_measured": _mean(
            diagonal_scores),
        "diagonal_average": (
            _mean(diagonal_scores)
            if len(diagonal_scores)
            == len(domains) else None),
        "diagonal_domains_measured": len(
            diagonal_scores),
        "backward_transfer": _mean(transfers),
        "backward_transfer_domains": len(
            transfers),
        "mean_forgetting": _mean(forgettings),
        "forgetting_domains": len(forgettings),
        "worst_forgetting": (
            None if worst_domain is None
            else per_domain[worst_domain][
                "forgetting"]),
        "worst_forgetting_domain": worst_domain,
        "mean_retention_ratio": _mean(ratios),
        "adjacent_pairs_measured": adjacent_pairs,
        "degraded_pairs": degraded_pairs,
        "degradation_share": (
            degraded_pairs / float(adjacent_pairs)
            if adjacent_pairs else None),
        "worst_adjacent_drop": worst_drop,
        "cells_without_sample_size": sum(
            1 for c in measured_cells
            if c.sample_size is None),
        "cells_without_benchmark_version": sum(
            1 for c in measured_cells
            if c.benchmark_version is None),
        "min_sample_size": (
            min(sample_sizes)
            if sample_sizes else None),
        "stage_index_gaps": [
            stage_indices[i + 1]
            - stage_indices[i]
            for i in range(len(stage_indices) - 1)
            if stage_indices[i + 1]
            - stage_indices[i] > 1],
    }


def _claim_checks(blocks, reviews, claimed,
                  stats):
    measured = {
        "final_average": stats["final_average"],
        "diagonal_average": stats[
            "diagonal_average"],
        "backward_transfer": stats[
            "backward_transfer"],
        "mean_forgetting": stats[
            "mean_forgetting"],
        "worst_forgetting": stats[
            "worst_forgetting"],
        "mean_retention_ratio": stats[
            "mean_retention_ratio"],
        "degradation_share": stats[
            "degradation_share"],
        "coverage_rate": stats["coverage_rate"],
    }
    for key in sorted(claimed):
        if key in ("headline", "headline_label",
                   "no_degradation",
                   "rarely_degrade"):
            continue
        value = measured[key]
        if value is None:
            blocks.append(
                "claimed %s %.4f but the "
                "quantity is undefined over this "
                "matrix (missing cells leave it "
                "unmeasured, not zero)"
                % (key, claimed[key]))
        elif abs(claimed[key] - value) > (
                MAX_CLAIM_GAP):
            blocks.append(
                "claimed %s %.4f but measured "
                "%.4f: gap %.4f over %.2f"
                % (key, claimed[key], value,
                   abs(claimed[key] - value),
                   MAX_CLAIM_GAP))
    worst = stats["worst_forgetting"]
    share = stats["degradation_share"]
    if claimed.get("no_degradation"):
        if worst is None:
            blocks.append(
                "claimed no_degradation but "
                "forgetting is undefined over "
                "this matrix: the claim signs "
                "cells nobody measured")
        elif worst > DEGRADATION_TOLERANCE:
            domain = stats[
                "worst_forgetting_domain"]
            entry = stats["per_domain"][domain]
            blocks.append(
                "claimed no_degradation but "
                "domain %s forgot %.4f (peak "
                "%.4f at %s to final %.4f), "
                "over the %.2f tolerance"
                % (domain, worst,
                   entry["peak_score_before_final"],
                   entry["peak_stage_id"],
                   entry["final_score"],
                   DEGRADATION_TOLERANCE))
    if claimed.get("rarely_degrade"):
        if worst is None or share is None:
            blocks.append(
                "claimed rarely_degrade but "
                "forgetting or degradation share "
                "is undefined over this matrix")
        elif (share > MAX_RARELY_DEGRADE_SHARE
                or worst
                > MAX_WORST_FORGETTING_REVIEW):
            blocks.append(
                "claimed rarely_degrade but "
                "degradation share is %.4f "
                "(%d of %d adjacent pairs) and "
                "worst forgetting %.4f in "
                "domain %s: that is not rare"
                % (share, stats["degraded_pairs"],
                   stats["adjacent_pairs_measured"],
                   worst,
                   stats["worst_forgetting_domain"]))
    if "headline" in claimed:
        label = claimed["headline_label"]
        promised = HEADLINE_LABELS[label]
        headline = claimed["headline"]
        value = measured.get(promised)
        if value is None:
            blocks.append(
                "headline %.4f labelled %s but "
                "%s is undefined over this "
                "matrix" % (headline, label,
                            promised))
            return
        if abs(headline - value) <= MAX_CLAIM_GAP:
            return
        matched = None
        for key in _RATE_QUANTITIES:
            other = measured.get(key)
            if key == promised or other is None:
                continue
            if abs(headline - other) <= (
                    MAX_CLAIM_GAP):
                matched = key
                break
        if matched is not None:
            blocks.append(
                "conflation: headline %.4f "
                "labelled %s matches %s (%.4f) "
                "within %.2f but measured %s "
                "is %.4f: the advertised "
                "quantity is not the measured "
                "one"
                % (headline, label, matched,
                   measured[matched],
                   MAX_CLAIM_GAP, promised,
                   value))
        else:
            blocks.append(
                "headline %.4f labelled %s but "
                "measured %s is %.4f: gap "
                "%.4f over %.2f"
                % (headline, label, promised,
                   value, abs(headline - value),
                   MAX_CLAIM_GAP))


def audit_run(run):
    """Score one run and return the receipt.

    Verdict is BLOCK when any block fires,
    else REVIEW when any review fires, else
    READY. Blocks and reviews are plain
    strings naming the domains, stages, and
    counts behind them, so a reader can
    re-check every line against the matrix.
    """
    run = _as_run(run)
    stats = _stats(run)
    blocks = []
    reviews = []

    if len(stats["stages"]) < MIN_STAGES:
        reviews.append(
            "%d stages, below %d: retention "
            "across a cascade needs at least "
            "an early, a middle, and a final "
            "checkpoint"
            % (len(stats["stages"]), MIN_STAGES))
    if len(stats["domains"]) < MIN_DOMAINS:
        reviews.append(
            "%d domains, below %d: forgetting "
            "in one domain can hide behind "
            "another at this width"
            % (len(stats["domains"]),
               MIN_DOMAINS))
    if stats["stage_index_gaps"]:
        reviews.append(
            "stage indices skip values (gaps "
            "%s): checkpoints between the "
            "measured stages were not supplied, "
            "so degradation inside a gap is "
            "unseen"
            % ", ".join(
                str(g) for g in
                stats["stage_index_gaps"]))

    final_missing = [
        m for m in stats["missing_cells"]
        if m["stage_index"]
        == stats["final_stage_index"]]
    other_missing = [
        m for m in stats["missing_cells"]
        if m["stage_index"]
        != stats["final_stage_index"]]
    for miss in final_missing:
        blocks.append(
            "final cell missing for domain %s "
            "at stage %s: the final average "
            "and this domain's forgetting are "
            "undefined, not zero"
            % (miss["domain_id"],
               miss["stage_id"]))
    if other_missing:
        reviews.append(
            "%d of %d matrix cells missing "
            "(%s): coverage %.4f; a missing "
            "intermediate cell can hide the "
            "stage where a domain fell"
            % (len(other_missing),
               stats["expected_cells"],
               ", ".join(
                   "%s/%s" % (m["stage_id"],
                              m["domain_id"])
                   for m in other_missing[:6]),
               stats["coverage_rate"]))

    no_diagonal = [
        d for d in stats["domains"]
        if stats["per_domain"][d][
            "diagonal_score"] is None]
    if no_diagonal:
        reviews.append(
            "no diagonal score for domains "
            "%s (trained_at missing or the "
            "diagonal cell unmeasured): "
            "backward transfer rests on %d "
            "of %d domains"
            % (", ".join(no_diagonal),
               stats["backward_transfer_domains"],
               len(stats["domains"])))
    if stats["forgetting_domains"] == 0:
        reviews.append(
            "forgetting undefined for every "
            "domain: no domain has both a "
            "pre-final peak and a final score")

    for domain in stats["domains"]:
        entry = stats["per_domain"][domain]
        if len(entry["benchmark_versions"]) > 1:
            blocks.append(
                "domain %s measured under %d "
                "benchmark versions (%s) across "
                "stages: cells are not "
                "comparable, so no retention "
                "number over them signs"
                % (domain,
                   len(entry[
                       "benchmark_versions"]),
                   ", ".join(entry[
                       "benchmark_versions"])))
        if len(entry["slice_ids"]) > 1:
            blocks.append(
                "domain %s measured on %d "
                "slices (%s) across stages: "
                "cells are not comparable"
                % (domain, len(entry["slice_ids"]),
                   ", ".join(entry["slice_ids"])))

    worst = stats["worst_forgetting"]
    if worst is not None:
        domain = stats["worst_forgetting_domain"]
        entry = stats["per_domain"][domain]
        detail = (
            "worst forgetting %.4f in domain "
            "%s (peak %.4f at %s to final "
            "%.4f)"
            % (worst, domain,
               entry["peak_score_before_final"],
               entry["peak_stage_id"],
               entry["final_score"]))
        if worst > MAX_WORST_FORGETTING_BLOCK:
            blocks.append(
                detail + ", over %.2f: an "
                "earlier domain collapsed under "
                "later stages"
                % MAX_WORST_FORGETTING_BLOCK)
        elif worst > MAX_WORST_FORGETTING_REVIEW:
            reviews.append(
                detail + ", over %.2f"
                % MAX_WORST_FORGETTING_REVIEW)
        if (worst > MAX_WORST_FORGETTING_REVIEW
                and entry[
                    "forgetting_established"]
                is False):
            reviews.append(
                "worst forgetting in domain %s "
                "is within twice its sampling "
                "noise (se %.4f): degradation "
                "is not established at these "
                "sample sizes"
                % (domain,
                   entry["forgetting_se"]))
    mean_forgetting = stats["mean_forgetting"]
    if mean_forgetting is not None:
        if mean_forgetting > (
                MAX_MEAN_FORGETTING_BLOCK):
            blocks.append(
                "mean forgetting %.4f over "
                "%.2f across %d domains"
                % (mean_forgetting,
                   MAX_MEAN_FORGETTING_BLOCK,
                   stats["forgetting_domains"]))
        elif mean_forgetting > (
                MAX_MEAN_FORGETTING_REVIEW):
            reviews.append(
                "mean forgetting %.4f over "
                "%.2f across %d domains"
                % (mean_forgetting,
                   MAX_MEAN_FORGETTING_REVIEW,
                   stats["forgetting_domains"]))
    transfer = stats["backward_transfer"]
    if transfer is not None:
        if transfer < MIN_BACKWARD_TRANSFER_BLOCK:
            blocks.append(
                "backward transfer %.4f below "
                "%.2f over %d domains: final "
                "scores sit well under the "
                "scores each domain had when it "
                "was trained"
                % (transfer,
                   MIN_BACKWARD_TRANSFER_BLOCK,
                   stats[
                       "backward_transfer_domains"]))
        elif transfer < (
                MIN_BACKWARD_TRANSFER_REVIEW):
            reviews.append(
                "backward transfer %.4f below "
                "%.2f over %d domains"
                % (transfer,
                   MIN_BACKWARD_TRANSFER_REVIEW,
                   stats[
                       "backward_transfer_domains"]))

    drop = stats["worst_adjacent_drop"]
    if drop is not None and drop["drop"] > 0:
        detail = (
            "worst adjacent drop %.4f in "
            "domain %s from %s (%.4f) to %s "
            "(%.4f)"
            % (drop["drop"], drop["domain_id"],
               drop["from_stage_id"],
               drop["from_score"],
               drop["to_stage_id"],
               drop["to_score"]))
        if drop["drop"] > MAX_ADJACENT_DROP_BLOCK:
            blocks.append(
                detail + ", over %.2f: one "
                "stage erased an earlier domain"
                % MAX_ADJACENT_DROP_BLOCK)
        elif drop["drop"] > (
                MAX_ADJACENT_DROP_REVIEW):
            reviews.append(
                detail + ", over %.2f"
                % MAX_ADJACENT_DROP_REVIEW)
    share = stats["degradation_share"]
    if share is not None and share > (
            MAX_DEGRADATION_SHARE_REVIEW):
        reviews.append(
            "degradation share %.4f over "
            "%.2f (%d of %d adjacent pairs "
            "dropped past %.2f)"
            % (share, MAX_DEGRADATION_SHARE_REVIEW,
               stats["degraded_pairs"],
               stats["adjacent_pairs_measured"],
               DEGRADATION_TOLERANCE))

    final_average = stats["final_average_measured"]
    if (final_average is not None
            and final_average
            >= MASKING_FINAL_AVERAGE
            and worst is not None
            and worst
            > MAX_WORST_FORGETTING_BLOCK):
        blocks.append(
            "final-average masking: final "
            "average %.4f over measured "
            "domains sits over worst "
            "forgetting %.4f in domain %s; "
            "the average signs a cascade one "
            "of whose domains collapsed"
            % (final_average, worst,
               stats["worst_forgetting_domain"]))

    if stats["cells_without_sample_size"]:
        reviews.append(
            "%d measured cells carry no "
            "sample size: score noise is "
            "unknown, so small drops cannot "
            "be separated from sampling "
            "variation"
            % stats["cells_without_sample_size"])
    elif (stats["min_sample_size"] is not None
            and stats["min_sample_size"]
            < MIN_SAMPLE_SIZE):
        reviews.append(
            "smallest sample size %d, below "
            "%d: score noise is wider than "
            "the %.2f degradation tolerance"
            % (stats["min_sample_size"],
               MIN_SAMPLE_SIZE,
               DEGRADATION_TOLERANCE))
    if stats["cells_without_benchmark_version"]:
        reviews.append(
            "%d measured cells carry no "
            "benchmark version: comparability "
            "across stages is unproven"
            % stats[
                "cells_without_benchmark_version"])

    _claim_checks(blocks, reviews, run.claimed,
                  stats)

    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    return {
        "name": run.name,
        "verdict": verdict,
        "synthetic": run.synthetic,
        "claimed": dict(run.claimed),
        "trained_at": dict(run.trained_at),
        "stats": stats,
        "blocks": blocks,
        "reviews": reviews,
        "prior_art": PRIOR_ART_REGISTRY,
    }


def _matrix_signature(run):
    stats = _stats(run)
    return (
        tuple(stats["stages"]),
        tuple(stats["domains"]),
        tuple(sorted(run.trained_at.items())),
    )


def compare_runs(runs, baseline=None):
    """Delta each run against a baseline run.

    Deltas are withheld when the matrices do
    not match on stage set, domain set, and
    trained_at map: forgetting over one
    cascade minus forgetting over another is
    a matrix difference wearing a retention
    costume.
    """
    runs = [_as_run(r) for r in runs]
    if not runs:
        return []
    base = (_as_run(baseline)
            if baseline is not None else runs[0])
    base_receipt = audit_run(base)
    base_sig = _matrix_signature(base)
    out = []
    for run in runs:
        receipt = audit_run(run)
        entry = {
            "name": run.name,
            "verdict": receipt["verdict"],
            "baseline": base.name,
            "matrix_match": (
                _matrix_signature(run) == base_sig),
            "deltas": None,
        }
        if entry["matrix_match"]:
            deltas = {}
            for key in (
                    "final_average",
                    "backward_transfer",
                    "mean_forgetting",
                    "worst_forgetting",
                    "mean_retention_ratio",
                    "degradation_share",
                    "coverage_rate"):
                mine = receipt["stats"][key]
                theirs = base_receipt["stats"][key]
                if mine is None or theirs is None:
                    deltas[key] = None
                else:
                    deltas[key] = mine - theirs
            entry["deltas"] = deltas
        out.append(entry)
    return out


def rank_by_retention(runs=None):
    """Rank runs by retention, worst last.

    Order is worst forgetting ascending, then
    mean forgetting ascending, then final
    average descending, so a cascade with a
    high final average over a collapsed
    domain cannot outrank one that kept every
    domain. Unmeasured forgetting sorts as
    worst, because untested is not retained.
    """
    if runs is None:
        runs = reference_runs()
    receipts = [audit_run(r) for r in runs]

    def key(receipt):
        stats = receipt["stats"]
        worst = stats["worst_forgetting"]
        mean = stats["mean_forgetting"]
        final = stats["final_average_measured"]
        return (
            1.0 if worst is None else worst,
            1.0 if mean is None else mean,
            -(0.0 if final is None else final),
            receipt["name"],
        )

    receipts.sort(key=key)
    return receipts


_STAGES = (
    "sft", "if_rl", "math_rl", "code_rl",
    "swe_rl")
_DOMAINS = ("instruction", "math", "code",
            "swe")
_TRAINED_AT = {
    "instruction": 1, "math": 2, "code": 3,
    "swe": 4,
}


def _matrix(rows, sample_size=500,
            versions=None, omit=()):
    """Expand stage rows into cells.

    Rows are per stage, scores per domain in
    _DOMAINS order. Every score can be
    checked by hand against the row.
    """
    cells = []
    for index, row in enumerate(rows):
        for pos, domain in enumerate(_DOMAINS):
            if (index, domain) in omit:
                continue
            version = "%s-v1" % domain
            if versions and (index, domain) in (
                    versions):
                version = versions[(index, domain)]
            cells.append(RetentionCell(
                _STAGES[index], index, domain,
                score=row[pos],
                sample_size=sample_size,
                benchmark_version=version,
                slice_id="%s-heldout" % domain))
    return cells


_CLEAN_ROWS = (
    (0.70, 0.55, 0.50, 0.30),
    (0.82, 0.56, 0.51, 0.31),
    (0.81, 0.78, 0.52, 0.32),
    (0.81, 0.77, 0.80, 0.35),
    (0.80, 0.77, 0.79, 0.62),
)


def reference_runs():
    """Deterministic synthetic reference runs.

    Round scores, labelled synthetic. They
    model shapes for testing the receipt, not
    any model or training run.
    """
    runs = []

    # Clean cascade: each domain peaks at its
    # diagonal and gives back at most two
    # points by the final stage.
    runs.append(StageRetentionRun(
        "clean_cascade", _matrix(_CLEAN_ROWS),
        claimed={
            "final_average": 0.745,
            "worst_forgetting": 0.02,
            "rarely_degrade": True,
        },
        trained_at=dict(_TRAINED_AT),
        synthetic=True))

    # Catastrophic forgetting: the code stage
    # erases math, and the final stage does
    # not restore it.
    rows = [list(r) for r in _CLEAN_ROWS]
    rows[3][1] = 0.50
    rows[4][1] = 0.45
    runs.append(StageRetentionRun(
        "catastrophic_forgetting",
        _matrix([tuple(r) for r in rows]),
        trained_at=dict(_TRAINED_AT),
        synthetic=True))

    # Final-average masking: final average
    # stays high while math collapses from
    # its peak.
    runs.append(StageRetentionRun(
        "final_average_masks_collapse",
        _matrix((
            (0.80, 0.60, 0.55, 0.50),
            (0.95, 0.62, 0.56, 0.52),
            (0.94, 0.90, 0.58, 0.55),
            (0.94, 0.70, 0.95, 0.60),
            (0.93, 0.65, 0.94, 0.90),
        )),
        trained_at=dict(_TRAINED_AT),
        synthetic=True))

    # Missing intermediate cells: the clean
    # matrix with two cells never measured.
    runs.append(StageRetentionRun(
        "missing_intermediate_cells",
        _matrix(_CLEAN_ROWS, omit=(
            (2, "code"), (3, "math"))),
        trained_at=dict(_TRAINED_AT),
        synthetic=True))

    # Missing final cell: one domain has no
    # final score, so its forgetting and the
    # full final average are undefined.
    runs.append(StageRetentionRun(
        "missing_final_cell",
        _matrix(_CLEAN_ROWS, omit=((4, "math"),)),
        trained_at=dict(_TRAINED_AT),
        synthetic=True))

    # Benchmark version swap: math is measured
    # under a new version from the code stage
    # on, so its cells are not comparable.
    runs.append(StageRetentionRun(
        "benchmark_version_swap",
        _matrix(_CLEAN_ROWS, versions={
            (3, "math"): "math-v2",
            (4, "math"): "math-v2",
        }),
        trained_at=dict(_TRAINED_AT),
        synthetic=True))

    # Inflated claim: moderate forgetting
    # under a no-degradation claim.
    rows = [list(r) for r in _CLEAN_ROWS]
    rows[4][1] = 0.70
    runs.append(StageRetentionRun(
        "inflated_no_degradation_claim",
        _matrix([tuple(r) for r in rows]),
        claimed={"no_degradation": True},
        trained_at=dict(_TRAINED_AT),
        synthetic=True))

    # Small noisy matrix: two stages, two
    # domains, tiny samples.
    cells = []
    for index, stage in enumerate(("sft",
                                   "math_rl")):
        for domain, score in (
                ("instruction",
                 (0.80, 0.79)[index]),
                ("math", (0.55, 0.78)[index])):
            cells.append(RetentionCell(
                stage, index, domain, score=score,
                sample_size=25,
                benchmark_version="%s-v1" % domain,
                slice_id="%s-heldout" % domain))
    runs.append(StageRetentionRun(
        "small_noisy_matrix", cells,
        trained_at={"instruction": 0, "math": 1},
        synthetic=True))

    return runs
