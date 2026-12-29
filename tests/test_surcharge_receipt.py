import json

import pytest

from trustrun.surcharge_receipt import (
    NextQuote,
    QuotedSurcharge,
    ShipmentRow,
    SurchargeHistory,
    SurchargeLineItem,
    audit_run,
    audit_surcharge_history,
    carrier_breakdown,
    compare_histories,
    labeled_rows,
    lane_breakdown,
    predict_next_quote,
    quantile,
    reference_runs,
    wilson_interval,
)


def _rows(prefix="s", count=60, hits=12, lane="lane_a",
          carrier="Carrier Alpha", mode="ocean",
          currency="USD", quote=1000.0, amount=40.0,
          source="all_shipments", unknown=(),
          excluded=(), start=0):
    rows = []
    for offset in range(count):
        index = start + offset
        is_hit = (
            int((offset + 1) * hits / float(count))
            > int(offset * hits / float(count)))
        billed = [("fuel", 50.0)]
        total = quote
        if is_hit:
            amt = amount(offset) if callable(amount) \
                else amount
            billed.append(("detention", amt))
            total = quote + amt
        date = "2026-%02d-%02d" % (
            1 + (index // 28) % 12, 1 + index % 28)
        rows.append(ShipmentRow(
            shipment_id="%s-%03d" % (prefix, index),
            lane=lane, carrier=carrier, mode=mode,
            currency=currency, quote_total=quote,
            billed_total=total, base_quote=quote - 50.0,
            base_billed=quote - 50.0,
            quoted_surcharges=[("fuel", 50.0)],
            billed_surcharges=billed,
            excluded_classes=excluded,
            unknown_classes=unknown,
            quote_date=date, ship_date=date,
            billed_date=date, source=source))
    return rows


def _history(rows, **kw):
    kw.setdefault("name", "test")
    kw.setdefault("provenance", "all_shipments")
    kw.setdefault("synthetic", True)
    return SurchargeHistory(rows=rows, **kw)


def _next_quote(**kw):
    kw.setdefault("lane", "lane_a")
    kw.setdefault("carrier", "Carrier Alpha")
    kw.setdefault("mode", "ocean")
    kw.setdefault("quote_total", 1000.0)
    return NextQuote(**kw)


def _by_name():
    return {h.name: audit_run(h)
            for h in reference_runs()}


def test_reference_verdicts():
    receipts = _by_name()
    assert receipts["clean_history"].verdict == "READY"
    assert receipts["denominator_conflation"].verdict \
        == "BLOCK"
    assert receipts["incomplete_quote_claim"].verdict \
        == "BLOCK"
    assert receipts["calibrated_interval"].verdict \
        == "READY"
    assert receipts["masking_lane"].verdict == "REVIEW"
    assert receipts["selection_bias_disputed"].verdict \
        == "REVIEW"
    assert receipts["inconsistent_totals"].verdict \
        == "BLOCK"
    assert receipts["small_n_wilson"].verdict == "REVIEW"
    assert receipts["percentage_only"].verdict == "REVIEW"
    assert receipts["average_of_percentages"].verdict \
        == "BLOCK"
    assert receipts["currency_mixing"].verdict == "BLOCK"


def test_clean_ready_exact_numbers():
    receipt = _by_name()["clean_history"]
    pooled = receipt.stats["pooled"]
    assert pooled["measured"] == 60
    assert pooled["hits"] == 12
    assert pooled["surcharge_incidence"] == 0.20
    assert receipt.blocks == []
    assert receipt.reviews == []
    assert receipt.prediction["issued"] is True


def test_denominator_conflation_named():
    receipt = _by_name()["denominator_conflation"]
    pooled = receipt.stats["pooled"]
    assert pooled["surcharge_incidence"] == 0.77
    assert pooled["unexpected_share_of_quote_spend"] \
        == pytest.approx(0.0154)
    assert any("denominator conflation" in b
               and "unexpected_share_of_quote_spend" in b
               for b in receipt.blocks)


def test_denominators_are_distinct_quantities():
    receipt = audit_run(_history(
        _rows(count=100, hits=50, amount=100.0)))
    pooled = receipt.stats["pooled"]
    assert pooled["surcharge_incidence"] == 0.50
    # 50 hits x 100 unexpected on 100 quotes of 1000.
    assert pooled["unexpected_share_of_quote_spend"] \
        == pytest.approx(0.05)
    assert pooled["unexpected_share_of_final_spend"] \
        == pytest.approx(5000.0 / 105000.0)
    assert pooled["mean_unexpected_pct_of_quote"] \
        == pytest.approx(0.05)
    assert pooled["mean_unexpected_pct_of_quote_hit"] \
        == pytest.approx(0.10)
    assert pooled["median_unexpected_pct_of_quote"] \
        == pytest.approx(0.05)


def test_headline_matching_label_signs():
    receipt = audit_run(_history(
        _rows(count=100, hits=50, amount=100.0),
        claimed={"headline": 0.05,
                 "headline_label":
                     "unexpected_share_of_quote_spend"}))
    assert receipt.verdict == "READY"


def test_surcharge_risk_rate_claim_checked_on_incidence():
    receipt = audit_run(_history(
        _rows(count=100, hits=77, amount=20.0),
        claimed={"surcharge_risk_rate": 0.05}))
    assert receipt.verdict == "BLOCK"
    assert any("surcharge_risk_rate" in b
               for b in receipt.blocks)


def test_incomplete_quote_claim_blocks_on_unknown():
    receipt = _by_name()["incomplete_quote_claim"]
    assert any("complete_quote cannot sign" in b
               and "unknown" in b
               for b in receipt.blocks)
    completeness = receipt.stats["completeness"]
    assert completeness["unknown_class_slots"] == 80
    assert completeness["quote_completeness_coverage"] \
        == pytest.approx(40.0 / 120.0)


def test_complete_quote_claim_blocks_on_unknown_rows():
    rows = _rows(count=40, hits=0, unknown=None)
    receipt = audit_run(_history(
        rows, claimed={"complete_quote": True}))
    assert receipt.verdict == "BLOCK"
    assert any("completeness unknown" in b
               for b in receipt.blocks)


def test_complete_quote_claim_signs_when_all_named():
    rows = _rows(count=40, hits=0)
    receipt = audit_run(_history(
        rows, claimed={"complete_quote": True}))
    assert receipt.verdict == "READY"


def test_excluded_but_billed_blocks_complete_claim():
    rows = _rows(count=40, hits=40,
                 excluded=("detention",))
    receipt = audit_run(_history(
        rows, claimed={"complete_quote": True}))
    assert receipt.verdict == "BLOCK"
    assert any("excluded" in b for b in receipt.blocks)


def test_prediction_refused_small_n():
    receipt = _by_name()["prediction_refused_small_n"]
    assert receipt.prediction["issued"] is False
    assert receipt.prediction["interval"] is None
    assert any("below the minimum" in r
               for r in receipt.prediction["refusals"])


def test_prediction_refused_basis_mismatch():
    receipt = _by_name()[
        "prediction_refused_basis_mismatch"]
    assert receipt.prediction["issued"] is False
    assert receipt.prediction["interval"] is None
    assert any("basis mismatch" in r
               for r in receipt.prediction["refusals"])


def test_prediction_refused_missing_provenance():
    receipt = _by_name()[
        "prediction_refused_no_provenance"]
    assert receipt.prediction["issued"] is False
    assert any("provenance missing" in r
               for r in receipt.prediction["refusals"])


def test_prediction_refused_disputed_history():
    history = _history(
        _rows(count=60, hits=30, source="disputed_only"),
        provenance="disputed_only",
        next_quote=_next_quote())
    prediction = predict_next_quote(history)
    assert prediction["issued"] is False
    assert prediction["interval"] is None
    assert any("disputed" in r
               for r in prediction["refusals"])


def test_prediction_refused_currency_mismatch():
    history = _history(
        _rows(count=60, hits=12),
        next_quote=_next_quote(currency="EUR"))
    prediction = predict_next_quote(history)
    assert prediction["issued"] is False
    assert any("currency EUR absent" in r
               for r in prediction["refusals"])


def test_prediction_refused_unit_mismatch():
    history = _history(
        _rows(count=60, hits=12),
        next_quote=_next_quote(unit_basis="per_kg"))
    prediction = predict_next_quote(history)
    assert prediction["issued"] is False
    assert any("unit_basis per_kg absent" in r
               for r in prediction["refusals"])


def test_calibrated_interval_issued_with_basis():
    receipt = _by_name()["calibrated_interval"]
    prediction = receipt.prediction
    assert prediction["issued"] is True
    interval = prediction["interval"]
    assert interval["low"] <= 1000.0 <= interval["high"]
    assert interval["coverage"] == 0.80
    basis = prediction["basis"]
    assert basis["comparable_n"] == 80
    assert basis["provenance"] == "all_shipments"
    assert basis["window_start"] is not None
    assert basis["window_end"] is not None


def test_interval_coverage_backtest_reported():
    receipt = _by_name()["calibrated_interval"]
    backtest = receipt.prediction["coverage_backtest"]
    assert backtest["stated_coverage"] == 0.80
    assert backtest["in_sample_coverage"] >= 0.80
    assert backtest["holdout_n"] > 0
    assert backtest["holdout_coverage"] is not None


def test_interval_scales_with_next_quote():
    history = _history(
        _rows(count=80, hits=40,
              amount=lambda i: (i % 5) * 20.0),
        next_quote=_next_quote(quote_total=2000.0))
    prediction = predict_next_quote(history)
    assert prediction["issued"] is True
    uplift = prediction["uplift_interval"]
    assert prediction["interval"]["high"] == \
        pytest.approx(2000.0 * (1.0 + uplift["high"]))


def test_masking_lane_reviews():
    receipt = _by_name()["masking_lane"]
    assert receipt.verdict == "REVIEW"
    assert any("masking" in r
               and "port_aurora_to_northfield" in r
               for r in receipt.reviews)
    lane = receipt.stats["by_lane"][
        "port_aurora_to_northfield"]
    assert lane["surcharge_incidence"] == 0.90
    assert receipt.stats["pooled"][
        "surcharge_incidence"] == 0.26


def test_masking_blocks_under_claim():
    rows = (_rows("cool", count=100, hits=10)
            + _rows("hot", count=50, hits=45,
                    lane="lane_b", start=500))
    receipt = audit_run(_history(
        rows, claimed={"surcharge_risk_rate": 55 / 150.0}))
    assert receipt.verdict == "BLOCK"
    assert any("masking" in b for b in receipt.blocks)


def test_masking_carrier_named():
    rows = (_rows("a", count=80, hits=8)
            + _rows("b", count=20, hits=18,
                    carrier="Carrier Beta", start=500))
    receipt = audit_run(_history(rows))
    assert any("masking: carrier Carrier Beta" in r
               for r in receipt.reviews)


def test_selection_bias_fleet_wide_blocks():
    rows = _rows(count=50, hits=45,
                 source="disputed_only")
    receipt = audit_run(_history(
        rows, provenance="disputed_only",
        claimed={"fleet_wide": True}))
    assert receipt.verdict == "BLOCK"
    assert any("fleet_wide cannot sign" in b
               and "selection bias" in b
               for b in receipt.blocks)


def test_selection_bias_without_claim_reviews():
    receipt = _by_name()["selection_bias_disputed"]
    assert receipt.verdict == "REVIEW"
    assert any("selection bias" in r
               for r in receipt.reviews)


def test_fleet_wide_blocks_without_provenance():
    rows = _rows(count=50, hits=10, source=None)
    receipt = audit_run(_history(
        rows, provenance=None,
        claimed={"fleet_wide": True}))
    assert receipt.verdict == "BLOCK"


def test_inconsistent_totals_block():
    receipt = _by_name()["inconsistent_totals"]
    assert receipt.verdict == "BLOCK"
    assert sum("does not reconcile" in b
               for b in receipt.blocks) == 3


def test_quote_total_reconciliation_blocks():
    rows = _rows(count=40, hits=0)
    rows[0].quote_total += 200.0
    rows[0].billed_total += 200.0
    receipt = audit_run(_history(rows))
    assert receipt.verdict == "BLOCK"
    assert any("quote total" in b
               and "does not reconcile" in b
               for b in receipt.blocks)


def test_percentage_only_headline_cannot_sign():
    rows = [ShipmentRow(
        shipment_id="pct-%d" % i, lane="lane_a",
        carrier="Carrier Alpha", mode="ocean",
        posted_unexpected_rate=0.05,
        posted_incidence=0.20,
        source="all_shipments") for i in range(10)]
    receipt = audit_run(_history(
        rows, claimed={"headline": 0.20,
                       "headline_label":
                           "surcharge_incidence"}))
    assert receipt.verdict == "BLOCK"
    assert receipt.stats["pooled"][
        "surcharge_incidence"] is None
    assert any("cannot sign" in b
               for b in receipt.blocks)


def test_average_of_percentages_trap_named():
    receipt = _by_name()["average_of_percentages"]
    assert receipt.stats["pooled"][
        "surcharge_incidence"] == pytest.approx(0.18)
    assert receipt.stats["average_of_lane_incidence"] \
        == pytest.approx(0.50)
    assert any("average-of-percentages trap" in b
               for b in receipt.blocks)


def test_count_weighted_pooled_claim_signs():
    rows = (_rows("big", count=90, hits=9)
            + _rows("small", count=10, hits=9,
                    lane="lane_b", start=500))
    receipt = audit_run(_history(
        rows, claimed={"pooled_incidence": 0.18}))
    assert not any("pooled_incidence" in b
                   for b in receipt.blocks)


def test_wilson_small_n_interval():
    low, high = wilson_interval(6, 8)
    assert low == pytest.approx(0.409, abs=0.01)
    assert high == pytest.approx(0.929, abs=0.01)
    receipt = _by_name()["small_n_wilson"]
    wilson = receipt.stats["pooled"][
        "incidence_wilson_95"]
    assert wilson["half_width"] > 0.15
    assert any("small-n incidence" in r
               for r in receipt.reviews)


def test_wilson_none_without_trials():
    assert wilson_interval(0, 0) is None


def test_currency_mixing_blocks_without_fx():
    receipt = _by_name()["currency_mixing"]
    assert receipt.verdict == "BLOCK"
    assert any("currency mixing" in b
               for b in receipt.blocks)
    # Incidence is currency-free and still computed.
    assert receipt.stats["pooled"][
        "surcharge_incidence"] == 0.20
    assert receipt.stats["pooled"][
        "unexpected_money"] is None


def test_currency_mixing_pools_with_fx():
    rows = (_rows("usd", count=40, hits=8)
            + _rows("eur", count=40, hits=8,
                    currency="EUR", start=500))
    receipt = audit_run(_history(
        rows, base_currency="USD",
        fx_rates={"EUR": 1.10}))
    assert not any("currency mixing" in b
                   for b in receipt.blocks)
    assert receipt.stats["pooled_currency"] == "USD"
    assert receipt.stats["pooled"][
        "unexpected_money"] == pytest.approx(
            8 * 40.0 + 8 * 40.0 * 1.10)


def test_duplicate_shipment_ids_block():
    rows = _rows(count=40, hits=4)
    rows.append(rows[0])
    receipt = audit_run(_history(rows))
    assert receipt.verdict == "BLOCK"
    assert any("duplicate shipment_id" in b
               for b in receipt.blocks)


def test_negative_amounts_block():
    rows = _rows(count=40, hits=0)
    rows[0].billed_surcharges = (
        SurchargeLineItem("detention", -25.0),)
    rows[0].billed_total = 975.0
    receipt = audit_run(_history(rows))
    assert receipt.verdict == "BLOCK"
    assert any("negative surcharge" in b
               for b in receipt.blocks)


def test_dates_out_of_order_block():
    rows = _rows(count=40, hits=0)
    rows[0].billed_date = "2025-01-01"
    receipt = audit_run(_history(rows))
    assert receipt.verdict == "BLOCK"
    assert any("dates out of order" in b
               for b in receipt.blocks)


def test_unrecognized_class_reviews_not_bucketed():
    rows = _rows(count=40, hits=0)
    rows[0].billed_surcharges = (
        SurchargeLineItem("fuel", 50.0),
        SurchargeLineItem("mystery_fee", 30.0))
    rows[0].billed_total = 1030.0
    receipt = audit_run(_history(rows))
    assert receipt.verdict == "REVIEW"
    assert any("unrecognized surcharge class "
               "mystery_fee" in r
               for r in receipt.reviews)
    # The money still counts as unexpected.
    assert receipt.stats["pooled"]["hits"] == 1


def test_known_classes_extension_recognizes():
    rows = _rows(count=40, hits=0)
    rows[0].billed_surcharges = (
        SurchargeLineItem("fuel", 50.0),
        SurchargeLineItem("mystery_fee", 30.0))
    rows[0].billed_total = 1030.0
    receipt = audit_run(_history(
        rows, known_classes=("mystery_fee",)))
    assert not any("unrecognized" in r
                   for r in receipt.reviews)


def test_named_class_overage_counts_unexpected():
    rows = _rows(count=40, hits=0)
    rows[0].billed_surcharges = (
        SurchargeLineItem("fuel", 90.0),)
    rows[0].billed_total = 1040.0
    receipt = audit_run(_history(rows))
    measure = receipt.stats["measures"][0]
    assert measure["unexpected"] == 40.0
    assert measure["unexpected_detail"][
        "named_class_overage_money"] == 40.0
    assert measure["hit"] is True


def test_named_class_under_quote_is_not_unexpected():
    rows = _rows(count=40, hits=0)
    rows[0].billed_surcharges = (
        SurchargeLineItem("fuel", 30.0),)
    rows[0].billed_total = 980.0
    receipt = audit_run(_history(rows))
    assert receipt.stats["measures"][0][
        "unexpected"] == 0.0
    assert receipt.stats["pooled"]["hits"] == 0


def test_named_without_amount_is_lower_bound():
    rows = _rows(count=40, hits=0)
    rows[0].quoted_surcharges = (
        QuotedSurcharge("fuel", None),)
    rows[0].billed_surcharges = (
        SurchargeLineItem("fuel", 90.0),)
    rows[0].billed_total = 1040.0
    receipt = audit_run(_history(rows))
    assert receipt.stats["measures"][0][
        "unexpected_lower_bound"] is True
    assert any("lower bound" in r
               for r in receipt.reviews)


def test_base_rate_movement_is_uplift_not_unexpected():
    rows = _rows(count=40, hits=0)
    for row in rows:
        row.base_billed += 100.0
        row.billed_total += 100.0
    receipt = audit_run(_history(rows))
    pooled = receipt.stats["pooled"]
    assert pooled["hits"] == 0
    assert pooled["pooled_uplift"] == pytest.approx(0.10)
    assert pooled["unexpected_money"] == 0.0


def test_predictable_claim_backtest_blocks():
    rows = _rows(count=80, hits=40, amount=200.0)
    receipt = audit_run(_history(
        rows, claimed={"predictable_within_pct": 0.05,
                       "predictable_coverage": 0.90}))
    assert receipt.verdict == "BLOCK"
    assert any("fails its backtest" in b
               for b in receipt.blocks)


def test_predictable_claim_signs_when_true():
    rows = _rows(count=80, hits=40, amount=40.0)
    receipt = audit_run(_history(
        rows, claimed={"predictable_within_pct": 0.05,
                       "predictable_coverage": 0.90}))
    assert receipt.verdict == "READY"


def test_predictable_claim_over_refused_interval_blocks():
    rows = _rows(count=12, hits=3)
    receipt = audit_run(_history(
        rows, next_quote=_next_quote(),
        claimed={"predictable_within_pct": 0.10}))
    assert receipt.verdict == "BLOCK"
    assert any("interval was refused" in b
               for b in receipt.blocks)


def test_max_unexpected_claim_breach_blocks():
    rows = _rows(count=40, hits=10, amount=300.0)
    receipt = audit_run(_history(
        rows, claimed={
            "max_unexpected_pct_of_quote": 0.10}))
    assert receipt.verdict == "BLOCK"
    assert any("breached" in b for b in receipt.blocks)


def test_magnitude_distribution_p90():
    rows = _rows(count=100, hits=100,
                 amount=lambda i: float(i + 1))
    receipt = audit_run(_history(rows))
    pooled = receipt.stats["pooled"]
    # Unexpected pcts run 0.001..0.100.
    assert pooled["p90_unexpected_pct_of_quote"] \
        == pytest.approx(0.0901, abs=0.001)
    assert pooled["median_unexpected_pct_of_quote"] \
        == pytest.approx(0.0505, abs=0.001)
    assert pooled["max_unexpected_pct_of_quote"] \
        == pytest.approx(0.100)


def test_quantile_definition():
    assert quantile([], 0.5) is None
    assert quantile([5.0], 0.9) == 5.0
    assert quantile([0.0, 10.0], 0.5) == 5.0
    assert quantile([0.0, 10.0, 20.0], 0.9) \
        == pytest.approx(18.0)


def test_simpson_mix_shift_named():
    baseline = (_rows("bcool", count=20, hits=2)
                + _rows("bhot", count=80, hits=64,
                        lane="lane_b", start=500))
    current = (_rows("cool", count=80, hits=16)
               + _rows("hot", count=20, hits=18,
                       lane="lane_b", start=900))
    receipt = audit_run(_history(
        current, baseline_rows=baseline))
    assert any("Simpson mix shift" in r
               for r in receipt.reviews)


def test_lane_and_carrier_breakdowns():
    rows = (_rows("a", count=40, hits=4)
            + _rows("b", count=40, hits=20,
                    lane="lane_b",
                    carrier="Carrier Beta", start=500))
    history = _history(rows)
    lanes = lane_breakdown(history)
    assert lanes["lane_a"]["surcharge_incidence"] == 0.10
    assert lanes["lane_b"]["surcharge_incidence"] == 0.50
    carriers = carrier_breakdown(history)
    assert carriers["Carrier Beta"]["hits"] == 20


def test_compare_histories_refuses_cross_provenance():
    clean = _history(_rows(count=40, hits=4),
                     name="clean")
    disputed = _history(
        _rows(count=40, hits=30,
              source="disputed_only"),
        name="disputed", provenance="disputed_only")
    entries = compare_histories([clean, disputed])
    assert entries[0]["comparable"] is True
    assert entries[1]["comparable"] is False
    assert entries[1]["deltas"] is None
    assert "refused" in entries[1]["refusal"]


def test_dict_input_accepted():
    receipt = audit_surcharge_history({
        "name": "dicts",
        "provenance": "all_shipments",
        "synthetic": True,
        "rows": [{
            "shipment_id": "d-%d" % i,
            "lane": "lane_a",
            "carrier": "Carrier Alpha",
            "mode": "ocean",
            "quote_total": 1000.0,
            "billed_total": 1000.0,
            "quoted_surcharges": [["fuel", 50.0]],
            "billed_surcharges": [["fuel", 50.0]],
            "source": "all_shipments",
        } for i in range(40)],
    })
    assert receipt.verdict == "READY"
    assert receipt.stats["pooled"]["hits"] == 0


def test_unknown_fields_rejected():
    with pytest.raises((ValueError, TypeError)):
        ShipmentRow(shipment_id="x", lane="l",
                    carrier="c", mode="ocean",
                    bogus=1)
    with pytest.raises(ValueError):
        _history(_rows(count=5, hits=0),
                 claimed={"bogus_claim": 0.1})


def test_headline_needs_label():
    with pytest.raises(ValueError):
        _history(_rows(count=5, hits=0),
                 claimed={"headline": 0.1})


def test_to_dict_json_serializable():
    for history in reference_runs():
        receipt = audit_run(history)
        payload = json.dumps(receipt.to_dict())
        assert receipt.verdict in payload
        assert receipt["verdict"] == receipt.verdict


def test_labeled_rows_cover_arms():
    rows = labeled_rows()
    arms = {r["arm"]: r for r in rows}
    assert len(rows) == len(reference_runs())
    assert arms["clean_history"]["verdict"] == "READY"
    assert arms["denominator_conflation"][
        "surcharge_incidence"] == 0.77
    assert arms["prediction_refused_small_n"][
        "prediction_issued"] is False
    assert arms["calibrated_interval"][
        "prediction_issued"] is True
    assert all(r["synthetic"] for r in rows)
    json.dumps(rows)


def test_zero_quote_total_blocks():
    rows = _rows(count=40, hits=0)
    rows[0].quote_total = 0.0
    receipt = audit_run(_history(rows))
    assert receipt.verdict == "BLOCK"
    assert any("zero quote total" in b
               for b in receipt.blocks)


def test_provenance_disagreement_reviews():
    rows = _rows(count=40, hits=4,
                 source="audited_only")
    receipt = audit_run(_history(rows))
    assert any("provenance disagreement" in r
               for r in receipt.reviews)
