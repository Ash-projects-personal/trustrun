"""Tests for the recipe novelty receipt.

Reference scenarios are synthetic with round
counts; expected values below are computed
by hand from those counts. Six expected
components throughout, so one component is
1/6 of every share.
"""

import pytest

from trustrun.recipe_novelty_receipt import (
    COMPONENTS,
    BuyerBar,
    CandidateSummary,
    ComponentRow,
    PriorComponentRow,
    RecipeNoveltyRun,
    audit_recipe_novelty,
    audit_run,
    best_candidate,
    candidate_breakdown,
    labeled_rows,
    reference_scenarios,
    summary,
)


def _run(name):
    for run in reference_scenarios():
        if run.name == name:
            return run
    raise AssertionError(name)


def _receipt(name):
    return audit_recipe_novelty(_run(name))


def _names(findings):
    return [finding.split(":")[0] for finding in findings]


def _priors():
    rows = []
    for prior in ("prior_a", "prior_b"):
        for component in COMPONENTS:
            rows.append(PriorComponentRow(
                prior_recipe=prior, component=component,
                fingerprint="%s_%s" % (prior, component)))
    return rows


_HONEST = {"data_mix": "new", "tokenizer": "variant",
           "architecture": "new", "optimizer_schedule": "variant",
           "regularization": "same", "compute_allocation": "same"}


def _rows(candidate="alpha", relations=None, fingerprints=None):
    relations = _HONEST if relations is None else relations
    fingerprints = fingerprints or {}
    rows = []
    for component in COMPONENTS:
        if component not in relations:
            continue
        relation = relations[component]
        if component in fingerprints:
            fingerprint = fingerprints[component]
        elif relation == "same":
            fingerprint = "prior_a_%s" % component
        else:
            fingerprint = "%s_%s" % (candidate, component)
        rows.append(ComponentRow(
            candidate=candidate, component=component,
            fingerprint=fingerprint, declared_relation=relation,
            prior_recipe=("prior_a"
                          if relation in ("variant", "new")
                          else None)))
    return rows


def _summary_row(candidate="alpha", score=0.80,
                 contamination=0.01, **kwargs):
    defaults = {"contamination_row_count": 1000}
    defaults.update(kwargs)
    return CandidateSummary(
        candidate=candidate, score=score,
        contamination_share=contamination, **defaults)


def _custom(rows=None, priors=None, summaries=None, **kwargs):
    return RecipeNoveltyRun(
        name="custom",
        component_rows=_rows() if rows is None else rows,
        prior_rows=_priors() if priors is None else priors,
        candidate_summaries=[_summary_row()]
        if summaries is None else summaries,
        synthetic=True, **kwargs)


def test_honest_novel_recipe_ready():
    receipt = _receipt("honest_novel_recipe_ready")
    assert receipt.verdict == "READY"
    assert receipt.blocks == []
    assert receipt.reviews == []
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["new_count"] == 2
    assert stats["variant_count"] == 2
    assert stats["same_count"] == 2
    assert stats["unverifiable_count"] == 0
    assert stats["novelty_share"] == pytest.approx(2.0 / 6.0)
    assert stats["coverage_share"] == 1.0
    assert stats["meets_buyer_bar"] is True
    assert receipt.candidate_verdicts == {"alpha": "READY"}


def test_new_method_without_new_components_blocks():
    receipt = _receipt("new_method_without_new_components")
    assert receipt.verdict == "BLOCK"
    names = _names(receipt.blocks)
    assert "new_method_claim_without_new_components" in names
    assert "below_buyer_new_component_bar" in names
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["new_count"] == 0
    assert stats["variant_count"] == 3
    assert stats["novelty_share"] == 0.0


def test_novelty_without_prior_rows_blocks():
    receipt = _receipt("novelty_without_prior_rows")
    assert receipt.verdict == "BLOCK"
    assert "novelty_without_prior_rows" in _names(receipt.blocks)
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["unverifiable_count"] == 6
    assert stats["new_count"] == 0
    assert stats["novelty_share"] == 0.0


def test_copied_component_claimed_new_blocks():
    receipt = _receipt("copied_component_claimed_new")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "copied_component_claimed_new"]
    stats = receipt.stats["candidates"]["alpha"]
    # data_mix recomputes same; architecture
    # is still genuinely new.
    assert stats["classifications"]["data_mix"] == "same"
    assert stats["matched_prior_recipes"]["data_mix"] == [
        "prior_a"]
    assert stats["new_count"] == 1
    assert stats["novelty_share"] == pytest.approx(1.0 / 6.0)


def test_contamination_unreported_clean_claim_blocks():
    receipt = _receipt("contamination_unreported_clean_claim")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "contamination_unreported_clean_claim"]
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["contamination_share"] is None
    assert stats["contamination_within_bar"] is False


def test_score_headline_over_contamination_blocks():
    receipt = _receipt("score_headline_over_contamination")
    assert receipt.verdict == "BLOCK"
    names = _names(receipt.blocks)
    assert "contamination_above_buyer_bar" in names
    assert "score_headline_over_contamination" in names


def test_clean_data_claim_above_bar_blocks_by_name():
    receipt = _receipt("clean_data_claim_above_bar")
    assert _names(receipt.blocks) == [
        "clean_data_claim_above_contamination_bar"]


def test_missing_component_keeps_denominator():
    receipt = _receipt("missing_component")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["missing_component"]
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["missing_components"] == ["compute_allocation"]
    # 2 new over 6 expected, not over 5 present.
    assert stats["novelty_share"] == pytest.approx(2.0 / 6.0)
    assert stats["coverage_share"] == pytest.approx(5.0 / 6.0)


def test_honest_replication_below_buyer_bar():
    receipt = _receipt("honest_replication_below_buyer_bar")
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == [
        "below_buyer_new_component_bar"]
    assert receipt.reviews == []


def test_best_candidate_meeting_bar():
    run = _run("best_candidate_meeting_bar")
    best = best_candidate(run)
    # gamma scores highest but has no new
    # component; beta is the best meeting bar.
    assert best["best_candidate_meeting_buyer_bar"][
        "candidate"] == "beta"
    assert best["candidates"] == ["beta", "alpha"]
    receipt = audit_recipe_novelty(run)
    assert receipt.candidate_verdicts["gamma"] == "BLOCK"
    assert receipt.candidate_verdicts["beta"] == "READY"


def test_claimed_novelty_share_mismatch_blocks():
    receipt = _receipt("claimed_novelty_share_mismatch")
    assert _names(receipt.blocks) == ["headline_mismatch"]


def test_variant_heavy_ready():
    receipt = _receipt("variant_heavy_ready")
    assert receipt.verdict == "READY"
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["new_count"] == 1
    assert stats["variant_count"] == 5
    assert stats["novelty_share"] == pytest.approx(1.0 / 6.0)
    assert stats["variant_share"] == pytest.approx(5.0 / 6.0)


def test_empty_comparison_blocks():
    receipt = audit_recipe_novelty(RecipeNoveltyRun(
        name="empty", synthetic=True))
    assert receipt.verdict == "BLOCK"
    assert _names(receipt.blocks) == ["empty_comparison"]


def test_no_candidate_summary_blocks():
    receipt = audit_recipe_novelty(_custom(summaries=[]))
    assert receipt.verdict == "BLOCK"
    assert "no_candidate_summary" in _names(receipt.blocks)


def test_contamination_without_measurement_rows_blocks():
    receipt = audit_recipe_novelty(_custom(summaries=[
        _summary_row(contamination_row_count=0)]))
    assert "contamination_without_measurement_rows" in _names(
        receipt.blocks)
    receipt = audit_recipe_novelty(_custom(summaries=[
        _summary_row(contamination_row_count=None)]))
    assert "contamination_without_measurement_rows" in _names(
        receipt.blocks)


def test_contamination_unreported_without_claim_blocks():
    receipt = audit_recipe_novelty(_custom(summaries=[
        _summary_row(contamination=None)]))
    assert _names(receipt.blocks) == ["contamination_unreported"]


def test_named_prior_not_supplied_blocks():
    rows = _rows()
    rows[0] = ComponentRow(
        candidate="alpha", component="data_mix",
        fingerprint="alpha_data_mix", declared_relation="new",
        prior_recipe="prior_missing")
    receipt = audit_recipe_novelty(_custom(rows=rows))
    assert "named_prior_not_supplied" in _names(receipt.blocks)


def test_unnamed_prior_comparison_reviews():
    rows = _rows()
    rows[0] = ComponentRow(
        candidate="alpha", component="data_mix",
        fingerprint="alpha_data_mix", declared_relation="new",
        prior_recipe=None)
    receipt = audit_recipe_novelty(_custom(rows=rows))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["unnamed_prior_comparison"]


def test_declared_variant_but_matches_prior_reviews():
    rows = _rows(fingerprints={"tokenizer": "prior_b_tokenizer"})
    receipt = audit_recipe_novelty(_custom(rows=rows))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == [
        "declared_variant_but_matches_prior"]
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["classifications"]["tokenizer"] == "same"
    assert stats["matched_prior_recipes"]["tokenizer"] == [
        "prior_b"]


def test_declared_same_but_differs_reviews():
    rows = _rows(fingerprints={
        "regularization": "alpha_regularization"})
    receipt = audit_recipe_novelty(_custom(rows=rows))
    assert "declared_same_but_differs" in _names(receipt.reviews)
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["classifications"]["regularization"] == "new"


def test_duplicate_component_row_blocks():
    rows = _rows() + _rows()[:1]
    receipt = audit_recipe_novelty(_custom(rows=rows))
    assert "duplicate_component_row" in _names(receipt.blocks)


def test_unexpected_component_reviews_and_skips_denominator():
    rows = _rows() + [ComponentRow(
        candidate="alpha", component="serving_stack",
        fingerprint="alpha_serving", declared_relation="new",
        prior_recipe="prior_a")]
    priors = _priors() + [PriorComponentRow(
        prior_recipe="prior_a", component="serving_stack",
        fingerprint="prior_a_serving")]
    receipt = audit_recipe_novelty(
        _custom(rows=rows, priors=priors))
    assert "unexpected_component" in _names(receipt.reviews)
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["expected_component_count"] == 6
    assert stats["novelty_share"] == pytest.approx(2.0 / 6.0)


def test_buyer_bar_min_novelty_share():
    run = _custom(buyer_bar=BuyerBar(min_novelty_share=0.5))
    receipt = audit_recipe_novelty(run)
    assert "below_buyer_novelty_share_bar" in _names(
        receipt.blocks)


def test_buyer_bar_min_score():
    run = _custom(buyer_bar=BuyerBar(min_score=0.90))
    receipt = audit_recipe_novelty(run)
    assert "below_buyer_score_bar" in _names(receipt.blocks)
    run = _custom(summaries=[_summary_row(score=None)],
                  buyer_bar=BuyerBar(min_score=0.90))
    receipt = audit_recipe_novelty(run)
    assert "score_unreported" in _names(receipt.blocks)


def test_buyer_bar_override_argument():
    receipt = audit_recipe_novelty(
        _run("honest_novel_recipe_ready"),
        buyer_bar={"max_contamination_share": 0.005})
    assert receipt.verdict == "BLOCK"
    assert "clean_data_claim_above_contamination_bar" in _names(
        receipt.blocks)


def test_relaxed_bar_lets_replication_sign():
    receipt = audit_recipe_novelty(
        _run("honest_replication_below_buyer_bar"),
        buyer_bar=BuyerBar(min_new_components=0))
    assert receipt.verdict == "READY"


def test_score_headline_matching_within_bar_ready():
    receipt = audit_recipe_novelty(_custom(summaries=[
        _summary_row(claimed_rate=0.80, claimed_label="score")]))
    assert receipt.verdict == "READY"


def test_score_headline_mismatch_blocks():
    receipt = audit_recipe_novelty(_custom(summaries=[
        _summary_row(claimed_rate=0.85, claimed_label="score")]))
    assert _names(receipt.blocks) == ["headline_mismatch"]


def test_novelty_headline_without_prior_rows_blocks():
    priors = [row for row in _priors()
              if row.component != "data_mix"]
    receipt = audit_recipe_novelty(_custom(
        priors=priors, summaries=[_summary_row(
            claimed_rate=0.3333, claimed_label="novelty_share")]))
    assert "novelty_headline_without_prior_rows" in _names(
        receipt.blocks)


def test_generic_headline_over_contamination_blocks():
    receipt = audit_recipe_novelty(_custom(summaries=[
        _summary_row(contamination=0.20, claimed_rate=0.3333,
                     claimed_label="overall")]))
    assert "novelty_only_headline" in _names(receipt.blocks)


def test_unlabelled_headline_reviews():
    receipt = audit_recipe_novelty(_custom(summaries=[
        _summary_row(claimed_rate=0.3333,
                     claimed_label="vibes")]))
    assert receipt.verdict == "REVIEW"
    assert _names(receipt.reviews) == ["unlabelled_headline"]


def test_headline_without_measurement_blocks():
    receipt = audit_recipe_novelty(_custom(summaries=[
        _summary_row(contamination=None, claimed_rate=0.01,
                     claimed_label="contamination_share")]))
    assert "headline_without_measurement" in _names(
        receipt.blocks)


def test_dict_rows_accepted():
    receipt = audit_recipe_novelty({
        "name": "dict_run",
        "component_rows": [
            {"candidate": "alpha", "component": component,
             "fingerprint": "alpha_%s" % component,
             "declared_relation": "new",
             "prior_recipe": "prior_a"}
            for component in COMPONENTS],
        "prior_rows": [
            {"prior_recipe": "prior_a", "component": component,
             "fingerprint": "prior_a_%s" % component}
            for component in COMPONENTS],
        "candidate_summaries": [
            {"candidate": "alpha", "score": 0.8,
             "contamination_share": 0.01,
             "contamination_row_count": 100}],
        "synthetic": True})
    assert receipt.verdict == "READY"
    stats = receipt.stats["candidates"]["alpha"]
    assert stats["novelty_share"] == 1.0


def test_list_of_component_rows_accepted():
    receipt = audit_run(_rows())
    assert receipt.verdict == "BLOCK"
    assert "no_candidate_summary" in _names(receipt.blocks)


def test_candidate_breakdown_and_summary():
    run = _run("honest_novel_recipe_ready")
    breakdown = candidate_breakdown(run)
    assert breakdown["alpha"]["verdict"] == "READY"
    text = summary(audit_recipe_novelty(run))
    assert "honest_novel_recipe_ready: READY" in text
    assert "alpha READY new 2 of 6" in text


def test_receipt_to_dict_carries_prior_art():
    receipt = _receipt("honest_novel_recipe_ready")
    as_dict = receipt.to_dict()
    assert as_dict["verdict"] == "READY"
    names = [entry["name"] for entry in as_dict["prior_art"]]
    assert "PreTrainBench" in names
    assert receipt["name"] == "honest_novel_recipe_ready"
    assert "novelty_share" in receipt.stats["denominators"]


def test_labeled_rows_cover_scenarios():
    rows = labeled_rows()
    assert len(rows) == len(reference_scenarios())
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "recipe_novelty_receipt"
               for row in rows)
    by_name = dict((row["scenario"], row) for row in rows)
    honest = by_name["honest_novel_recipe_ready"]
    assert honest["verdict"] == "READY"
    assert honest["candidates"]["alpha"]["new_count"] == 2
    assert honest["best_candidate_meeting_buyer_bar"][
        "candidate"] == "alpha"


def test_validation_rejects_bad_rows():
    with pytest.raises(ValueError):
        ComponentRow(candidate="", component="data_mix",
                     fingerprint="x")
    with pytest.raises(ValueError):
        ComponentRow(candidate="alpha", component="data_mix",
                     fingerprint="x",
                     declared_relation="revolutionary")
    with pytest.raises(ValueError):
        CandidateSummary(candidate="alpha",
                         contamination_share=1.5)
    with pytest.raises(ValueError):
        CandidateSummary(candidate="alpha", score=float("inf"))
    with pytest.raises(ValueError):
        BuyerBar(max_contamination_share=None)
    with pytest.raises(ValueError):
        BuyerBar(min_new_components=-1)
    with pytest.raises(ValueError):
        RecipeNoveltyRun(expected_components=("data_mix",
                                               "data_mix"))
    with pytest.raises(ValueError):
        audit_recipe_novelty(42)


def test_declared_relation_normalised():
    row = ComponentRow(candidate="alpha", component="data_mix",
                       fingerprint="x", declared_relation="New")
    assert row.declared_relation == "new"
