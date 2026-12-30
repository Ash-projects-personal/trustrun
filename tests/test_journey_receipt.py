import json

import pytest

from trustrun.journey_receipt import (
    ContactRow,
    JourneyHistory,
    agent_breakdown,
    audit_journey_history,
    audit_run,
    compare_histories,
    labeled_rows,
    quantile,
    rank_agents,
    reference_runs,
    wilson_interval,
)


def _row(contact_id="c1", customer_id="cust1",
         issue_key="billing", agent="Aurora",
         started_at="2026-01-01", contained=True,
         claimed_resolved=True, **kw):
    return ContactRow(
        contact_id=contact_id,
        customer_id=customer_id,
        issue_key=issue_key, agent=agent,
        started_at=started_at, contained=contained,
        claimed_resolved=claimed_resolved, **kw)


def _history(rows, **kw):
    kw.setdefault("name", "test")
    kw.setdefault("observation_end", "2026-03-01")
    kw.setdefault("synthetic", True)
    return JourneyHistory(rows=rows, **kw)


def _bulk(prefix="b", count=40, agent="Aurora",
          contained=True, claimed=True):
    return [
        _row(contact_id="%s-%03d" % (prefix, i),
             customer_id="%s-cust-%03d" % (prefix, i),
             agent=agent, contained=contained,
             claimed_resolved=claimed)
        for i in range(count)]


def _by_name():
    return {h.name: audit_run(h)
            for h in reference_runs()}


def test_reference_verdicts():
    receipts = _by_name()
    assert receipts["clean_resolution"].verdict \
        == "READY"
    assert receipts[
        "containment_as_resolution"].verdict \
        == "BLOCK"
    assert receipts[
        "ranking_inversion_claimed_best"].verdict \
        == "BLOCK"
    assert receipts[
        "ranking_inversion_unclaimed"].verdict \
        == "REVIEW"
    assert receipts["censored_headline"].verdict \
        == "BLOCK"
    assert receipts["small_history"].verdict \
        == "REVIEW"
    assert receipts[
        "claimed_but_handed_off"].verdict == "BLOCK"
    assert receipts[
        "contained_only_provenance"].verdict \
        == "BLOCK"
    assert receipts["masking_by_issue"].verdict \
        == "REVIEW"
    assert receipts["honest_high_burden"].verdict \
        == "READY"
    assert receipts["two_agents_aligned"].verdict \
        == "READY"
    assert receipts["empty_history"].verdict \
        == "REVIEW"
    assert receipts["duplicate_contact_id"].verdict \
        == "BLOCK"


def test_clean_resolution_numbers():
    receipt = _by_name()["clean_resolution"]
    pooled = receipt.stats["pooled"]
    assert pooled["eligible_contacts"] == 63
    assert pooled["contained_contacts"] == 57
    assert pooled["containment_rate"] == \
        pytest.approx(57 / 63)
    assert pooled["verified_contacts"] == 51
    assert pooled["verified_resolution_rate"] == \
        pytest.approx(51 / 63)
    assert pooled["repeat_contacts"] == 3
    assert receipt.stats["burden"]["journeys"] == 60
    assert receipt.blocks == []
    assert receipt.reviews == []


def test_containment_as_resolution_is_conflation():
    receipt = _by_name()["containment_as_resolution"]
    assert any("label conflation" in b
               for b in receipt.blocks)
    pooled = receipt.stats["pooled"]
    assert pooled["containment_rate"] == \
        pytest.approx(0.90)
    assert pooled["verified_resolution_rate"] == \
        pytest.approx(51 / 90)


def test_ranking_inversion_pair_and_tau():
    receipt = _by_name()["ranking_inversion_unclaimed"]
    rankings = receipt.stats["rankings"]
    assert rankings["by_containment"] == \
        ["Fast", "Steady"]
    assert rankings["by_verified_resolution"] == \
        ["Steady", "Fast"]
    assert rankings["inversion_count"] == 1
    assert rankings["kendall_tau"] == -1.0
    inversion = rankings["inversions"][0]
    assert inversion["higher_by_containment"] \
        == "Fast"
    assert inversion[
        "higher_by_verified_resolution"] == "Steady"


def test_claimed_best_by_containment_blocks():
    receipt = _by_name()[
        "ranking_inversion_claimed_best"]
    assert any("best by containment only" in b
               for b in receipt.blocks)


def test_censored_headline_blocks():
    receipt = _by_name()["censored_headline"]
    pooled = receipt.stats["pooled"]
    assert pooled["censored_claimed_contacts"] == 54
    assert pooled["verified_resolution_rate"] is None
    assert any("censored" in b
               for b in receipt.blocks)


def test_honest_high_burden_signs_ready():
    receipt = _by_name()["honest_high_burden"]
    burden = receipt.stats["burden"]
    assert burden["repeat_contacts"] == 35
    assert burden["contacts_per_journey"] == \
        pytest.approx(75 / 40)
    assert burden[
        "contacts_per_verified_resolution"] == \
        pytest.approx(75 / 34)
    assert receipt.verdict == "READY"


def test_empty_history_rates_are_none():
    receipt = _by_name()["empty_history"]
    pooled = receipt.stats["pooled"]
    assert pooled["eligible_contacts"] == 0
    assert pooled["containment_rate"] is None
    assert pooled["verified_resolution_rate"] is None
    assert receipt.stats["burden"]["journeys"] == 0
    assert receipt.stats["rankings"][
        "kendall_tau"] is None


def test_repeat_exactly_at_window_boundary_fails():
    rows = _bulk(count=40)
    rows.append(_row(
        contact_id="repeat", customer_id="b-cust-000",
        started_at="2026-01-08"))
    receipt = audit_run(_history(rows))
    pooled = receipt.stats["pooled"]
    assert pooled["repeat_contacts"] == 1
    assert pooled["failed_verification_contacts"] == 1


def test_repeat_after_window_opens_new_journey():
    rows = _bulk(count=40)
    rows.append(_row(
        contact_id="later", customer_id="b-cust-000",
        started_at="2026-01-09"))
    receipt = audit_run(_history(rows))
    pooled = receipt.stats["pooled"]
    assert pooled["repeat_contacts"] == 0
    assert pooled["failed_verification_contacts"] == 0
    assert receipt.stats["burden"]["journeys"] == 41


def test_different_issue_repeat_does_not_fail():
    rows = _bulk(count=40)
    rows.append(_row(
        contact_id="other", customer_id="b-cust-000",
        issue_key="shipping",
        started_at="2026-01-03"))
    receipt = audit_run(_history(rows))
    assert receipt.stats["pooled"][
        "failed_verification_contacts"] == 0
    assert receipt.stats["pooled"][
        "repeat_contacts"] == 0


def test_different_customer_same_issue_no_repeat():
    rows = _bulk(count=40)
    rows.append(_row(
        contact_id="other", customer_id="someone-else",
        started_at="2026-01-03"))
    receipt = audit_run(_history(rows))
    assert receipt.stats["pooled"][
        "repeat_contacts"] == 0


def test_chain_of_three_counts_two_repeats():
    rows = _bulk(count=40)
    rows.append(_row(
        contact_id="r1", customer_id="b-cust-000",
        started_at="2026-01-05"))
    rows.append(_row(
        contact_id="r2", customer_id="b-cust-000",
        started_at="2026-01-11"))
    receipt = audit_run(_history(rows))
    burden = receipt.stats["burden"]
    assert burden["repeat_contacts"] == 2
    assert burden["max_contacts_per_journey"] == 3
    assert burden["journeys_with_repeat"] == 1


def test_window_is_declared_not_fixed():
    rows = _bulk(count=40)
    rows.append(_row(
        contact_id="r1", customer_id="b-cust-000",
        started_at="2026-01-05"))
    narrow = audit_run(_history(rows, window_days=3))
    wide = audit_run(_history(rows, window_days=7))
    assert narrow.stats["pooled"][
        "repeat_contacts"] == 0
    assert wide.stats["pooled"][
        "repeat_contacts"] == 1


def test_window_sensitivity_reported():
    receipt = _by_name()["clean_resolution"]
    sensitivity = receipt.stats["window_sensitivity"]
    assert sorted(sensitivity) == ["1", "14", "3", "7"]
    assert sensitivity["7"][
        "verified_contacts"] == 51
    assert sensitivity["1"][
        "repeat_contacts"] == 0


def test_censored_claims_leave_denominator():
    rows = _bulk(count=40)
    receipt = audit_run(_history(
        rows, observation_end="2026-01-04"))
    pooled = receipt.stats["pooled"]
    assert pooled["censored_claimed_contacts"] == 40
    assert pooled["verifiable_claimed_contacts"] == 0
    assert pooled["verified_of_claimed_rate"] is None


def test_observation_end_defaults_and_reviews():
    receipt = audit_run(JourneyHistory(
        name="t", rows=_bulk(count=40),
        synthetic=True))
    assert receipt.stats[
        "observation_end_supplied"] is False
    assert any("observation_end not supplied" in r
               for r in receipt.reviews)


def test_claimed_rate_mismatch_blocks():
    receipt = audit_run(_history(
        _bulk(count=40),
        claimed={"containment_rate": 0.50}))
    assert receipt.verdict == "BLOCK"
    assert any("does not match" in b
               for b in receipt.blocks)


def test_claimed_rate_within_rounding_signs():
    receipt = audit_run(_history(
        _bulk(count=40),
        claimed={"containment_rate": 0.996}))
    assert receipt.verdict == "READY"


def test_unknown_claimed_label_blocks():
    receipt = audit_run(_history(
        _bulk(count=40),
        claimed={"deflection_rate": 0.50}))
    assert receipt.verdict == "BLOCK"
    assert any("not a rate" in b
               for b in receipt.blocks)


def test_claimed_best_agent_neither_blocks():
    rows = _bulk(prefix="a", count=40, agent="Aurora")
    rows += _bulk(prefix="b", count=40, agent="Boreal",
                  contained=False, claimed=False)
    receipt = audit_run(_history(
        rows, claimed={"best_agent": "Boreal"}))
    assert receipt.verdict == "BLOCK"


def test_unrankable_agent_named_not_dropped():
    rows = _bulk(prefix="a", count=40, agent="Aurora")
    rows += _bulk(prefix="b", count=5, agent="Tiny")
    receipt = audit_run(_history(rows))
    rankings = receipt.stats["rankings"]
    assert rankings["unrankable_agents"] == ["Tiny"]
    assert any("unrankable" in r
               for r in receipt.reviews)


def test_tied_agents_are_not_inversions():
    rows = _bulk(prefix="a", count=40, agent="Aurora")
    rows += _bulk(prefix="b", count=40, agent="Boreal")
    receipt = audit_run(_history(rows))
    rankings = receipt.stats["rankings"]
    assert rankings["inversion_count"] == 0
    assert rankings["tied_pairs"] == 1
    assert rankings["kendall_tau"] is None


def test_agent_breakdown_and_rank_agents():
    history = [h for h in reference_runs()
               if h.name
               == "ranking_inversion_unclaimed"][0]
    breakdown = agent_breakdown(history)
    assert breakdown["Fast"]["containment_rate"] == \
        pytest.approx(72 / 75)
    assert breakdown["Steady"][
        "verified_resolution_rate"] == \
        pytest.approx(40 / 52)
    assert rank_agents(history)[
        "best_by_verified_resolution"] == "Steady"


def test_repeat_by_other_agent_still_fails_first():
    rows = _bulk(prefix="a", count=40, agent="Aurora")
    rows.append(_row(
        contact_id="handoff-repeat",
        customer_id="a-cust-000", agent="Boreal",
        started_at="2026-01-03"))
    receipt = audit_run(_history(rows))
    assert receipt.stats["by_agent"]["Aurora"][
        "failed_verification_contacts"] == 1


def test_compare_histories_same_basis():
    base = _history(_bulk(count=40), name="base")
    other = _history(
        _bulk(count=40, contained=False,
              claimed=False), name="other")
    result = compare_histories([base, other])
    assert result[1]["comparable"] is True
    assert result[1]["deltas"][
        "containment_rate"] == pytest.approx(-1.0)


def test_compare_histories_cross_window_refused():
    base = _history(_bulk(count=40), name="base")
    other = _history(_bulk(count=40), name="other",
                     window_days=3)
    result = compare_histories([base, other])
    assert result[1]["comparable"] is False
    assert result[1]["deltas"] is None
    assert "cross-basis" in result[1]["refusal"]


def test_compare_histories_cross_provenance_refused():
    base = _history(_bulk(count=40), name="base")
    other = _history(_bulk(count=40), name="other",
                     provenance="surveyed_only")
    result = compare_histories([base, other])
    assert result[1]["comparable"] is False


def test_dict_rows_and_history_accepted():
    receipt = audit_journey_history({
        "name": "dicts",
        "observation_end": "2026-03-01",
        "synthetic": True,
        "rows": [{
            "contact_id": "c%d" % i,
            "customer_id": "cust%d" % i,
            "issue_key": "billing",
            "agent": "Aurora",
            "started_at": "2026-01-01",
            "contained": True,
            "claimed_resolved": True}
            for i in range(40)]})
    assert receipt.verdict == "READY"


def test_malformed_row_rejected():
    with pytest.raises(ValueError):
        _row(started_at="not-a-date")
    with pytest.raises(ValueError):
        _row(contained="yes")
    with pytest.raises(ValueError):
        _row(contact_id="")
    with pytest.raises(ValueError):
        _row(effort_minutes=-1)
    with pytest.raises(ValueError):
        _row(ended_at="2025-12-31")


def test_malformed_history_rejected():
    with pytest.raises(ValueError):
        _history(_bulk(count=2), window_days=0)
    with pytest.raises(ValueError):
        _history(_bulk(count=2),
                 claimed={"containment_rate": 1.5})
    with pytest.raises(ValueError):
        audit_run("not a history")
    with pytest.raises(ValueError):
        _history(["not a row"])


def test_datetime_and_z_timestamps():
    rows = _bulk(count=40)
    rows[0] = _row(
        contact_id="b-000", customer_id="b-cust-000",
        started_at="2026-01-01T09:00:00Z",
        ended_at="2026-01-01T09:30:00Z")
    rows.append(_row(
        contact_id="r1", customer_id="b-cust-000",
        started_at="2026-01-08T09:30:00Z"))
    receipt = audit_run(_history(rows))
    assert receipt.stats["pooled"][
        "repeat_contacts"] == 1


def test_customer_confirmed_rate():
    rows = _bulk(count=40)
    for row in rows[:10]:
        row.customer_confirmed = True
    receipt = audit_run(_history(rows))
    assert receipt.stats["pooled"][
        "customer_confirmed_rate"] == \
        pytest.approx(0.25)


def test_effort_burden_per_verified():
    rows = _bulk(count=40)
    for row in rows:
        row.effort_minutes = 10.0
    receipt = audit_run(_history(rows))
    burden = receipt.stats["burden"]
    assert burden[
        "effort_minutes_per_verified_resolution"] \
        == pytest.approx(10.0)
    assert burden[
        "extra_contacts_per_verified_resolution"] \
        == pytest.approx(0.0)


def test_effort_unknown_is_none_not_zero():
    receipt = audit_run(_history(_bulk(count=40)))
    assert receipt.stats["burden"][
        "effort_minutes_per_verified_resolution"] \
        is None


def test_selected_provenance_without_claim_reviews():
    receipt = audit_run(_history(
        _bulk(count=40),
        provenance="contained_only"))
    assert receipt.verdict == "REVIEW"
    assert any("selected subset" in r
               for r in receipt.reviews)


def test_silent_failure_pool_reviews():
    rows = []
    for i in range(40):
        rows.append(_row(
            contact_id="s-%03d" % i,
            customer_id="s-cust-%03d" % i))
        rows.append(_row(
            contact_id="s-r%03d" % i,
            customer_id="s-cust-%03d" % i,
            started_at="2026-01-03"))
    receipt = audit_run(_history(rows))
    assert any("silent-failure" in r
               for r in receipt.reviews)


def test_input_order_does_not_change_result():
    history = [h for h in reference_runs()
               if h.name == "clean_resolution"][0]
    shuffled = JourneyHistory(
        name="shuffled",
        rows=list(reversed(history.rows)),
        observation_end="2026-03-01",
        claimed=dict(history.claimed),
        synthetic=True)
    assert audit_run(shuffled).stats["pooled"] == \
        audit_run(history).stats["pooled"]


def test_receipt_to_dict_is_json_serializable():
    receipt = _by_name()["clean_resolution"]
    payload = json.loads(json.dumps(
        receipt.to_dict()))
    assert payload["verdict"] == "READY"
    assert payload["prior_art"]
    assert all(not entry["claimed_here"]
               for entry in payload["prior_art"])
    assert receipt["name"] == "clean_resolution"


def test_wilson_interval_bounds():
    interval = wilson_interval(50, 100)
    assert interval["low"] < 0.5 < interval["high"]
    assert wilson_interval(0, 0)["low"] is None


def test_quantile_edges():
    assert quantile([], 0.5) is None
    assert quantile([3], 0.9) == 3.0
    assert quantile([1, 2, 3, 4], 0.5) == \
        pytest.approx(2.5)


def test_labeled_rows_cover_reference_arms():
    rows = labeled_rows()
    assert len(rows) == len(reference_runs())
    assert all(row["synthetic"] for row in rows)
    assert all(row["module"] == "journey_receipt"
               for row in rows)
    verdicts = [row["verdict"] for row in rows]
    assert verdicts.count("READY") == 3
    assert verdicts.count("BLOCK") == 6
    assert verdicts.count("REVIEW") == 4
    json.dumps(rows)
