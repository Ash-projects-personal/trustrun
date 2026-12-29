import pytest

from trustrun.overturn_ledger import (
    OverturnLedgerRun,
    PostingRow,
    audit_run,
    compare_runs,
    rank_by_denial_rate,
    rank_rows,
    reference_runs,
)


def _by_name():
    return {r.name: audit_run(r)
            for r in reference_runs()}


def _run(name):
    return [r for r in reference_runs()
            if r.name == name][0]


def _row(payer="payer_a", request_type="standard",
         requests=100000, denied=8000,
         appealed=920, overturned=736,
         extended=3000, avg=3.0, median=2.0,
         **kw):
    kw.setdefault("program", "medicare_advantage")
    kw.setdefault("period", "2025")
    kw.setdefault("partial_denial_basis", "denial")
    kw.setdefault("drugs_excluded", True)
    kw.setdefault("members", 500000)
    return PostingRow(
        payer, kw.pop("program"), kw.pop("period"),
        request_type=request_type,
        requests=requests,
        approved=requests - denied,
        denied_total=denied,
        appealed=appealed,
        overturned_total=overturned,
        extended_approved=extended,
        decision_time_avg_days=avg,
        decision_time_median_days=median,
        **kw)


def _split(payer="payer_a", **kw):
    return [
        _row(payer, "standard", **kw),
        _row(payer, "expedited", requests=10000,
             denied=1000, appealed=115,
             overturned=92, extended=200,
             avg=1.2, median=1.0),
    ]


def test_reference_verdicts():
    receipts = _by_name()
    assert receipts["clean_posting"][
        "verdict"] == "READY"
    assert receipts["high_overturn_low_appeal"][
        "verdict"] == "BLOCK"
    assert receipts[
        "denominator_conflation_headline"][
            "verdict"] == "BLOCK"
    assert receipts["inconsistent_counts"][
        "verdict"] == "BLOCK"
    assert receipts["missing_required_fields"][
        "verdict"] == "REVIEW"
    assert receipts["percentage_only_posting"][
        "verdict"] == "REVIEW"
    assert receipts["rollup_average_of_percents"][
        "verdict"] == "BLOCK"
    # Combined masking reviews rather than
    # blocks: the counts are consistent, the
    # presentation understates expedited.
    assert receipts["combined_masks_expedited"][
        "verdict"] == "REVIEW"
    # The set audits at review; ranking across
    # its bases is what refuses, tested below.
    assert receipts["cross_basis_ranking_refused"][
        "verdict"] == "REVIEW"
    assert receipts["small_appeal_denominator"][
        "verdict"] == "REVIEW"


def test_clean_pooled_rates_exact():
    stats = _by_name()["clean_posting"]["stats"]
    pooled = stats["pooled"]
    assert pooled["counts"]["requests"] == 110000
    assert pooled["counts"]["denied"] == 9000
    assert pooled["counts"]["appealed"] == 1035
    assert pooled["counts"]["overturned"] == 828
    rates = pooled["rates"]
    assert rates["denial_rate"] == pytest.approx(
        9000 / 110000.0)
    assert rates["approval_rate"] == (
        pytest.approx(101000 / 110000.0))
    assert rates["appeal_rate"] == pytest.approx(
        1035 / 9000.0)
    assert rates["overturn_rate_appealed"] == (
        pytest.approx(0.80))
    assert rates["overturn_share_of_denials"] == (
        pytest.approx(828 / 9000.0))
    assert rates["overturn_share_of_requests"] == (
        pytest.approx(828 / 110000.0))
    assert rates["unappealed_denial_share"] == (
        pytest.approx(7965 / 9000.0))
    assert rates[
        "final_denial_rate_after_appeal"] == (
            pytest.approx(8172 / 110000.0))
    assert rates["extension_share"] == (
        pytest.approx(3200 / 110000.0))
    assert rates["approval_rate_after_appeal"] == (
        pytest.approx(101828 / 110000.0))


def test_denominators_named():
    pooled = _by_name()["clean_posting"][
        "stats"]["pooled"]
    denominators = pooled["rate_denominators"]
    assert denominators["denial_rate"] == (
        "denied/requests")
    assert denominators["overturn_rate_appealed"] \
        == "overturned/appealed"
    assert denominators[
        "overturn_share_of_denials"] == (
            "overturned/denied")
    assert denominators[
        "final_denial_rate_after_appeal"] == (
            "(denied-overturned)/requests")


def test_members_counted_once_per_contract():
    pooled = _by_name()["clean_posting"][
        "stats"]["pooled"]
    # Standard and expedited rows carry the
    # same 500,000 members; pooled membership
    # is 500,000, not 1,000,000.
    assert pooled["counts"]["members"] == 500000
    assert pooled["rates"][
        "denials_per_1000_members"] == (
            pytest.approx(18.0))


def test_high_overturn_low_appeal_numbers():
    receipt = _by_name()["high_overturn_low_appeal"]
    rates = receipt["stats"]["pooled"]["rates"]
    assert rates["overturn_rate_appealed"] == (
        pytest.approx(0.80))
    assert rates["appeal_rate"] == pytest.approx(
        0.115)
    assert rates["overturn_share_of_denials"] == (
        pytest.approx(0.092))
    assert any("most_denials_overturned" in b
               and "overturned/denied" in b
               for b in receipt["blocks"])


def test_conflation_headline_named():
    receipt = _by_name()[
        "denominator_conflation_headline"]
    assert any("conflation" in b
               and "overturn_share_of_denials" in b
               for b in receipt["blocks"])


def test_conflation_share_of_requests():
    run = _run("clean_posting")
    run.claimed = {
        "overturn_rate": 828 / 110000.0}
    receipt = audit_run(run)
    assert receipt["verdict"] == "BLOCK"
    assert any("conflation" in b
               and "overturn_share_of_requests" in b
               for b in receipt["blocks"])


def test_denial_claim_conflated_with_final():
    run = _run("clean_posting")
    run.claimed = {
        "denial_rate": 8172 / 110000.0}
    receipt = audit_run(run)
    assert any("conflation" in b
               and "final_denial_rate" in b
               for b in receipt["blocks"])


def test_approval_claim_conflated_with_after_appeal():
    run = _run("clean_posting")
    run.claimed = {
        "approval_rate": 101828 / 110000.0}
    receipt = audit_run(run)
    assert any("conflation" in b
               and "approval_rate_after_appeal" in b
               for b in receipt["blocks"])


def test_honest_headline_passes():
    run = _run("clean_posting")
    run.claimed = {
        "headline": 0.80,
        "headline_label": "overturn_rate",
    }
    assert audit_run(run)["verdict"] == "READY"


def test_inconsistent_overturned_over_appealed():
    receipt = _by_name()["inconsistent_counts"]
    assert any("overturned 1136 exceeds "
               "appealed 920" in b
               for b in receipt["blocks"])


def test_appealed_over_denied_blocks():
    rows = _split()
    rows[0].appealed = 9000
    receipt = audit_run(OverturnLedgerRun(
        "bad", rows, synthetic=True))
    assert any("appealed 9000 exceeds denied "
               "8000" in b
               for b in receipt["blocks"])


def test_denied_over_requests_blocks():
    row = _row(requests=1000, denied=800,
               appealed=100, overturned=50)
    row.denied_total = 1200
    receipt = audit_run(OverturnLedgerRun(
        "bad", [row], synthetic=True))
    assert any("denied 1200 exceeds requests "
               "1000" in b
               for b in receipt["blocks"])


def test_approved_plus_denied_over_requests():
    row = _row()
    row.approved = 99000
    receipt = audit_run(OverturnLedgerRun(
        "bad", [row], synthetic=True))
    assert any("approved 99000 plus denied 8000"
               in b for b in receipt["blocks"])


def test_parts_against_total_blocks():
    row = PostingRow(
        "payer_a", "medicare_advantage", "2025",
        request_type="standard",
        requests=100000, approved=92000,
        denied_full=6000, denied_partial=2000,
        denied_total=9000, appealed=920,
        overturned_total=736,
        extended_approved=3000,
        decision_time_avg_days=3.0,
        decision_time_median_days=2.0,
        partial_denial_basis="denial",
        drugs_excluded=True)
    receipt = audit_run(OverturnLedgerRun(
        "bad", [row], synthetic=True))
    assert any("denied_full 6000" in b
               for b in receipt["blocks"])


def test_extended_over_approved_blocks():
    row = _row(extended=99999)
    receipt = audit_run(OverturnLedgerRun(
        "bad", [row], synthetic=True))
    assert any("extended_approved 99999 exceeds "
               "approved" in b
               for b in receipt["blocks"])


def test_posted_percentage_inconsistent():
    row = _row(posted_denied_rate=0.20)
    receipt = audit_run(OverturnLedgerRun(
        "bad", [row], synthetic=True))
    assert any("posted_denied_rate 0.2000" in b
               and "denied/requests" in b
               for b in receipt["blocks"])


def test_posted_after_appeal_no_denominator():
    # 0.50 matches neither overturned/appealed
    # (0.80), overturned/denied (0.092), nor
    # overturned/requests (0.00736).
    row = _row(
        posted_approved_after_appeal_rate=0.50)
    receipt = audit_run(OverturnLedgerRun(
        "bad", [row], synthetic=True))
    assert any("matches no denominator" in b
               for b in receipt["blocks"])


def test_negative_counts_rejected():
    with pytest.raises(ValueError):
        _row(denied=-1)
    with pytest.raises(ValueError):
        PostingRow(
            "payer_a", "medicare_advantage",
            "2025", requests=True)
    with pytest.raises(ValueError):
        PostingRow(
            "payer_a", "medicare_advantage",
            "2025", posted_denied_rate=1.2)
    with pytest.raises(ValueError):
        _row(avg=-1.0)


def test_missing_fields_named_and_none():
    receipt = _by_name()["missing_required_fields"]
    entry = receipt["stats"]["per_row"][0]
    assert entry["missing_required_fields"] == [
        "approved_after_appeal_pct",
        "extension_pct",
        "decision_time_avg_days",
        "decision_time_median_days",
    ]
    assert entry["rates"][
        "overturn_rate_appealed"] is None
    assert entry["rates"]["appeal_rate"] is None
    assert entry["rates"]["denial_rate"] == (
        pytest.approx(0.08))
    text = " ".join(receipt["reviews"])
    assert "standard and expedited split" in text
    assert "definition basis unproven" in text


def test_percentage_only_none_rates():
    receipt = _by_name()["percentage_only_posting"]
    for entry in receipt["stats"]["per_row"]:
        assert entry["percentage_only"] is True
        assert entry["rates"]["denial_rate"] is None
        assert entry["counts"]["requests"] is None
    assert receipt["stats"]["per_row"][0][
        "posted"]["posted_denied_rate"] == 0.08
    assert receipt["stats"]["pooled"]["rates"][
        "denial_rate"] is None


def test_percentage_only_count_claim_blocks():
    run = _run("percentage_only_posting")
    run.claimed = {"overturn_rate": 0.80}
    receipt = audit_run(run)
    assert receipt["verdict"] == "BLOCK"
    assert any("percentage-only posting cannot "
               "sign a count-based claim" in b
               for b in receipt["blocks"])


def test_percentage_only_posted_claim_reviews():
    run = _run("percentage_only_posting")
    run.rows = run.rows[:1]
    run.claimed = {"denial_rate": 0.08}
    receipt = audit_run(run)
    assert receipt["verdict"] == "REVIEW"
    assert any("review strength only" in r
               for r in receipt["reviews"])


def test_rollup_average_of_percents_named():
    receipt = _by_name()[
        "rollup_average_of_percents"]
    check = receipt["stats"]["rollups"][0]
    assert check["recomputed_rates"][
        "denial_rate"] == pytest.approx(
            7000 / 110000.0)
    assert check[
        "unweighted_average_denial_rate"] == (
            pytest.approx(0.125))
    assert any(
        "unweighted-average-of-percentages" in b
        for b in receipt["blocks"])
    # Pooled totals count contracts once and
    # exclude the rollup row.
    assert receipt["stats"]["pooled"]["counts"][
        "denied"] == 7000
    assert any("rollup excluded" in e["reason"]
               for e in receipt["stats"][
                   "excluded_from_pooled"])


def test_correct_rollup_no_block():
    rows = [
        _row("payer_a", requests=100000,
             denied=5000, appealed=575,
             overturned=460, extended=2000,
             contract_id="contract_a"),
        _row("payer_a", requests=10000,
             denied=2000, appealed=230,
             overturned=184, extended=200,
             contract_id="contract_b"),
        _row("payer_a", requests=110000,
             denied=7000, appealed=805,
             overturned=644, extended=2200,
             is_rollup=True),
    ]
    receipt = audit_run(OverturnLedgerRun(
        "rollup_ok", rows, synthetic=True))
    assert receipt["blocks"] == []


def test_combined_masking_and_canonical_pool():
    receipt = _by_name()["combined_masks_expedited"]
    flag = receipt["stats"]["combined_masking"][0]
    assert flag["combined_denial_rate"] == (
        pytest.approx(9000 / 110000.0))
    assert flag["expedited_denial_rate"] == (
        pytest.approx(0.40))
    assert any("masks expedited" in r
               for r in receipt["reviews"])
    # Combined row excluded from the pool; the
    # split sums to the same 110,000 requests.
    assert receipt["stats"]["pooled"]["counts"][
        "requests"] == 110000
    assert any("combined row excluded" in e["reason"]
               for e in receipt["stats"][
                   "excluded_from_pooled"])


def test_cross_basis_ranking_refused():
    run = _run("cross_basis_ranking_refused")
    result = rank_rows(run.rows)
    assert result["verdict"] == "BLOCK"
    assert result["ranked"] == []
    assert any("cross-basis ranking refused" in b
               for b in result["blocks"])


def test_rank_within_cohort():
    rows = [
        _row("payer_high", denied=10000,
             appealed=1150, overturned=920),
        _row("payer_low", denied=5000,
             appealed=575, overturned=460),
        PostingRow(
            "payer_pct", "medicare_advantage",
            "2025", request_type="standard",
            partial_denial_basis="denial",
            drugs_excluded=True,
            posted_denied_rate=0.07),
    ]
    result = rank_rows(rows)
    assert [e["payer_id"]
            for e in result["ranked"]] == [
                "payer_low", "payer_high"]
    assert result["ranked"][0]["denial_rate"] == (
        pytest.approx(0.05))
    assert [e["row_id"]
            for e in result["excluded"]] == [
                "payer_pct/-/medicare_advantage/"
                "2025/standard"]
    assert result["verdict"] == "REVIEW"


def test_rank_rollup_against_contract_refused():
    run = _run("rollup_average_of_percents")
    result = rank_rows(run.rows)
    assert result["verdict"] == "BLOCK"
    assert any("not peers" in b
               for b in result["blocks"])


def test_small_denominator_wilson():
    receipt = _by_name()["small_appeal_denominator"]
    entry = receipt["stats"]["per_row"][0]
    interval = entry[
        "overturn_rate_appealed_wilson"]
    assert interval["low"] < 10 / 12.0
    assert interval["high"] > 10 / 12.0
    assert interval["width"] > 0.3
    assert any("appealed count 12 below 30" in r
               and "unstable" in r
               for r in receipt["reviews"])


def test_estimated_wrongful_denials_refused():
    run = _run("clean_posting")
    run.claimed = {
        "estimated_wrongful_denials": 6400}
    receipt = audit_run(run)
    assert receipt["verdict"] == "BLOCK"
    assert any("refused by name" in b
               for b in receipt["blocks"])
    pooled = receipt["stats"]["pooled"]
    assert pooled["estimated_wrongful_denials"] \
        is None
    assert pooled["wrongful_denial_rate"] is None


def test_low_denial_thresholds():
    run = _run("clean_posting")
    run.claimed = {"low_denial": True,
                   "low_denial_threshold": 0.05}
    receipt = audit_run(run)
    assert any("low_denial" in b
               and "0.0500 threshold" in b
               for b in receipt["blocks"])
    # Default threshold is 0.10; the clean
    # pooled rate 0.0818 signs under it.
    run.claimed = {"low_denial": True}
    assert audit_run(run)["verdict"] == "READY"


def test_most_denials_overturned_true_case():
    rows = [
        _row("payer_a", denied=8000,
             appealed=6000, overturned=5000),
        _row("payer_a", "expedited",
             requests=10000, denied=1000,
             appealed=800, overturned=700,
             extended=200, avg=1.2, median=1.0),
    ]
    receipt = audit_run(OverturnLedgerRun(
        "most", rows,
        claimed={"most_denials_overturned": True},
        synthetic=True))
    assert receipt["stats"]["pooled"]["rates"][
        "overturn_share_of_denials"] == (
            pytest.approx(5700 / 9000.0))
    assert receipt["blocks"] == []


def test_appeals_rarely_succeed():
    run = _run("clean_posting")
    run.claimed = {"appeals_rarely_succeed": True}
    receipt = audit_run(run)
    assert any("appeals_rarely_succeed" in b
               for b in receipt["blocks"])
    rows = [
        _row("payer_a", appealed=920,
             overturned=92),
        _row("payer_a", "expedited",
             requests=10000, denied=1000,
             appealed=115, overturned=11,
             extended=200, avg=1.2, median=1.0),
    ]
    receipt = audit_run(OverturnLedgerRun(
        "rare", rows,
        claimed={"appeals_rarely_succeed": True},
        synthetic=True))
    assert receipt["blocks"] == []


def test_fast_decisions_timeframes():
    run = _run("clean_posting")
    run.rows[1].decision_time_avg_days = 4.0
    run.claimed = {"fast_decisions": True}
    receipt = audit_run(run)
    assert receipt["verdict"] == "BLOCK"
    assert any("fast_decisions" in b
               and "expedited timeframe" in b
               for b in receipt["blocks"])


def test_fast_decisions_needs_split():
    receipt = audit_run(OverturnLedgerRun(
        "one_type", [_row()],
        claimed={"fast_decisions": True},
        synthetic=True))
    assert any("fast_decisions" in b
               and "split" in b
               for b in receipt["blocks"])


def test_claimed_undefined_blocks():
    run = _run("missing_required_fields")
    run.claimed = {"overturn_rate": 0.80}
    receipt = audit_run(run)
    assert receipt["verdict"] == "BLOCK"
    assert any("undefined" in b
               for b in receipt["blocks"])


def test_numeric_claim_gap_blocks():
    run = _run("clean_posting")
    run.claimed = {"denial_rate": 0.20}
    receipt = audit_run(run)
    assert any("claimed denial_rate 0.2000" in b
               for b in receipt["blocks"])


def test_compare_runs_match_and_mismatch():
    clean = _run("clean_posting")
    high = _run("high_overturn_low_appeal")
    cross = _run("cross_basis_ranking_refused")
    out = compare_runs([clean, high, cross],
                       baseline=clean)
    assert out[0]["comparable"] is True
    assert out[0]["deltas"]["denial_rate"] == (
        pytest.approx(0.0))
    assert out[1]["comparable"] is True
    assert out[2]["comparable"] is False
    assert out[2]["deltas"] is None
    assert "cross-basis" in out[2]["refusal"]
    assert compare_runs([]) == []


def test_rank_by_denial_rate():
    clean = _run("clean_posting")
    lower = OverturnLedgerRun(
        "lower", _split("payer_low"), synthetic=True)
    lower.rows[0].denied_total = 4000
    lower.rows[0].approved = 96000
    lower.rows[0].appealed = 460
    lower.rows[0].overturned_total = 368
    result = rank_by_denial_rate([clean, lower])
    assert [e["name"] for e in result["ranked"]] \
        == ["lower", "clean_posting"]
    cross = _run("cross_basis_ranking_refused")
    refused = rank_by_denial_rate([clean, cross])
    assert refused["verdict"] == "BLOCK"
    assert refused["ranked"] == []


def test_simpson_masking_with_baseline():
    current = [
        _row("payer_a", requests=90000,
             denied=4500, appealed=518,
             overturned=414, contract_id="a"),
        _row("payer_a", requests=10000,
             denied=3000, appealed=345,
             overturned=276, contract_id="b"),
    ]
    baseline = [
        _row("payer_a", requests=10000,
             denied=400, appealed=46,
             overturned=37, contract_id="a",
             period="2024"),
        _row("payer_a", requests=90000,
             denied=22500, appealed=2588,
             overturned=2070, contract_id="b",
             period="2024"),
    ]
    receipt = audit_run(OverturnLedgerRun(
        "simpson", current,
        baseline_rows=baseline, synthetic=True))
    simpson = receipt["stats"]["simpson"]
    assert simpson["masking"] is True
    assert simpson["parent_denial_rate"] == (
        pytest.approx(7500 / 100000.0))
    assert simpson[
        "parent_baseline_denial_rate"] == (
            pytest.approx(22900 / 100000.0))
    assert len(simpson["contracts_worsened"]) == 2
    assert any("Simpson" in r
               for r in receipt["reviews"])
    # Without a baseline the check is None.
    receipt = audit_run(OverturnLedgerRun(
        "no_baseline", current, synthetic=True))
    assert receipt["stats"]["simpson"] is None


def test_decision_time_reviews():
    row = _row(avg=40.0, median=35.0)
    receipt = audit_run(OverturnLedgerRun(
        "slow", [row], synthetic=True))
    text = " ".join(receipt["reviews"])
    assert "sanity bound" in text
    assert "CMS-0057-F standard timeframe" in text
    row = _row(avg=20.0, median=1.0)
    receipt = audit_run(OverturnLedgerRun(
        "wild", [row], synthetic=True))
    assert any("wildly inconsistent" in r
               for r in receipt["reviews"])


def test_unexplained_remainder_reviews():
    row = _row()
    row.approved = 80000
    receipt = audit_run(OverturnLedgerRun(
        "gap", [row], synthetic=True))
    assert any("unexplained" in r
               for r in receipt["reviews"])


def test_claim_payer_id_scopes_pool():
    run = _run("cross_basis_ranking_refused")
    run.claim_payer_id = "invented_iota"
    run.claimed = {"denial_rate": 0.0818}
    receipt = audit_run(run)
    assert receipt["stats"]["pooled"]["rates"][
        "denial_rate"] == pytest.approx(
            9000 / 110000.0)
    assert receipt["blocks"] == []


def test_dict_input_and_unknown_fields():
    receipt = audit_run({
        "name": "dict_run",
        "rows": [{
            "payer_id": "payer_a",
            "program": "medicaid",
            "period": "2025",
            "request_type": "standard",
            "requests": 1000,
            "approved": 900,
            "denied_total": 100,
            "appealed": 12,
            "overturned_total": 10,
            "extended_approved": 30,
            "decision_time_avg_days": 3.0,
            "decision_time_median_days": 2.0,
            "partial_denial_basis": "denial",
            "drugs_excluded": False,
        }],
    })
    assert receipt["name"] == "dict_run"
    assert receipt["stats"]["pooled"]["rates"][
        "denial_rate"] == pytest.approx(0.10)
    with pytest.raises(ValueError):
        audit_run({"name": "x", "rows": [],
                   "bogus": 1})
    with pytest.raises(ValueError):
        OverturnLedgerRun(
            "x", [_row()], claimed={"bogus": 0.5})


def test_duplicate_row_and_headline_label():
    with pytest.raises(ValueError):
        OverturnLedgerRun(
            "dup", [_row(), _row()])
    with pytest.raises(ValueError):
        OverturnLedgerRun(
            "x", [_row()],
            claimed={"headline": 0.9})
    with pytest.raises(ValueError):
        OverturnLedgerRun(
            "x", [_row()],
            claimed={"headline": 0.9,
                     "headline_label": "vibes"})


def test_prior_art_credited():
    receipt = _by_name()["clean_posting"]
    names = [p["name"]
             for p in receipt["prior_art"]]
    assert any("KFF" in n for n in names)
    assert any("CMS-0057-F" in n for n in names)
    assert any("AuthDenied" in n for n in names)
    assert any("Coverage Rights" in n
               for n in names)
    assert receipt["synthetic"] is True
