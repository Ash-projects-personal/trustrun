import pytest

from trustrun.connector_custody_receipt import (
    PRIOR_ART_REGISTRY,
    REFERENCE_INVENTORIES,
    CustodyInventory,
    audit_inventory,
    compare_inventories,
    rank_by_custody_safety,
)


def _ready(**overrides):
    fields = dict(
        inventoried_connectors=20,
        credentials_total=1000, static_keys=50,
        oauth_grants=600, short_lived_tokens=350,
        unknown_type=0, broad_scope_static=0,
        unrotated_over_year=0, orphaned=0,
        unused_over_90d=0,
        distributed_revocation_connectors=0,
        end_users_total=100000,
        end_users_exposed_static=2000,
        worst_connector_end_users=500,
        compromised_class_active=0,
        owner_named=True)
    fields.update(overrides)
    return CustodyInventory("custody", 20, **fields)


def test_reference_arms_verdicts():
    verdicts = {r.name: audit_inventory(r)["verdict"]
                for r in REFERENCE_INVENTORIES}
    assert verdicts["static-heavy-control"] == "BLOCK"
    assert verdicts["mixed-control"] == "REVIEW"
    assert verdicts[
        "oauth-shortlived-control"] == "READY"
    assert verdicts[
        "partial-inventory-control"] == "REVIEW"
    assert verdicts[
        "silent-custodian-control"] == "BLOCK"


def test_reference_arms_synthetic_labelled():
    for inv in REFERENCE_INVENTORIES:
        receipt = audit_inventory(inv)
        assert receipt["synthetic"] is True
        assert "synthetic_reference" in receipt["flags"]


def test_prior_art_registry_credits_sources():
    names = " ".join(e["name"] + " " + e["author"]
                     for e in PRIOR_ART_REGISTRY)
    assert "Pipedream" in names
    assert "Blast-Radius" in names
    assert "SecurEnds" in names
    pipedream = PRIOR_ART_REGISTRY[0]["finding"]
    assert "static API keys" in pipedream
    assert "not disclosed" in pipedream


def test_ready_baseline():
    receipt = audit_inventory(_ready())
    assert receipt["verdict"] == "READY"
    assert receipt["inventory_coverage"] == 1.0
    assert receipt["static_share_inventoried"] == 0.05
    assert receipt["exposure_is_lower_bound"] is False
    assert receipt["unreported_fields"] == ()


def test_compromised_class_active_blocks():
    receipt = audit_inventory(_ready(
        compromised_class_active=1))
    assert receipt["verdict"] == "BLOCK"
    assert "compromised_class_active" in \
        receipt["flags"]


def test_coverage_below_half_blocks():
    receipt = audit_inventory(_ready(
        inventoried_connectors=9))
    assert receipt["verdict"] == "BLOCK"
    assert "coverage_below_block" in receipt["flags"]
    assert receipt["exposure_is_lower_bound"] is True


def test_coverage_at_half_is_review_not_block():
    receipt = audit_inventory(_ready(
        inventoried_connectors=10))
    assert receipt["verdict"] == "REVIEW"
    assert "coverage_incomplete" in receipt["flags"]


def test_one_uninventoried_connector_caps_review():
    receipt = audit_inventory(_ready(
        inventoried_connectors=19))
    assert receipt["verdict"] == "REVIEW"
    assert receipt["connectors_uninventoried"] == 1


def test_broad_static_large_blast_blocks():
    receipt = audit_inventory(_ready(
        broad_scope_static=5,
        worst_connector_end_users=10000))
    assert receipt["verdict"] == "BLOCK"
    assert "broad_static_large_blast" in \
        receipt["flags"]


def test_broad_static_small_blast_reviews():
    receipt = audit_inventory(_ready(
        broad_scope_static=5,
        worst_connector_end_users=9999))
    assert receipt["verdict"] == "REVIEW"
    assert "broad_scope_static" in receipt["flags"]
    assert "broad_static_large_blast" not in \
        receipt["flags"]


def test_large_blast_without_broad_static_no_block():
    receipt = audit_inventory(_ready(
        worst_connector_end_users=90000))
    assert receipt["verdict"] == "READY"


def test_static_share_high_reviews():
    receipt = audit_inventory(_ready(
        static_keys=300, oauth_grants=400,
        short_lived_tokens=300))
    assert receipt["verdict"] == "REVIEW"
    assert "static_share_high" in receipt["flags"]


def test_static_share_at_ceiling_passes():
    receipt = audit_inventory(_ready(
        static_keys=250, oauth_grants=450,
        short_lived_tokens=300))
    assert "static_share_high" not in receipt["flags"]
    assert receipt["verdict"] == "READY"


def test_blast_share_high_reviews():
    receipt = audit_inventory(_ready(
        end_users_exposed_static=20000))
    assert receipt["verdict"] == "REVIEW"
    assert "blast_share_high" in receipt["flags"]
    assert receipt["blast_share_static"] == 0.2


def test_unrotated_over_year_reviews():
    receipt = audit_inventory(_ready(
        unrotated_over_year=3))
    assert receipt["verdict"] == "REVIEW"
    assert "unrotated_over_year" in receipt["flags"]


def test_orphaned_reviews():
    receipt = audit_inventory(_ready(orphaned=2))
    assert receipt["verdict"] == "REVIEW"
    assert "orphaned_credentials" in receipt["flags"]


def test_unused_active_reviews():
    receipt = audit_inventory(_ready(
        unused_over_90d=7))
    assert receipt["verdict"] == "REVIEW"
    assert "unused_credentials_active" in \
        receipt["flags"]


def test_unknown_type_reviews():
    receipt = audit_inventory(_ready(
        unknown_type=10, short_lived_tokens=340))
    assert receipt["verdict"] == "REVIEW"
    assert "unknown_custody_type" in receipt["flags"]


def test_unclassified_remainder_flagged():
    receipt = audit_inventory(_ready(
        credentials_total=1010))
    assert receipt["unclassified_credentials"] == 10
    assert "unclassified_credentials" in \
        receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_distributed_revocation_reviews():
    receipt = audit_inventory(_ready(
        distributed_revocation_connectors=1))
    assert receipt["verdict"] == "REVIEW"
    assert "distributed_revocation" in receipt["flags"]


def test_unnamed_owner_caps_review():
    receipt = audit_inventory(_ready(
        owner_named=False))
    assert receipt["verdict"] == "REVIEW"
    assert "owner_not_named" in receipt["flags"]


def test_unreported_distinct_from_zero():
    receipt = audit_inventory(_ready(
        end_users_exposed_static=None,
        compromised_class_active=None))
    assert receipt["verdict"] == "REVIEW"
    assert "compromised_class_active" in \
        receipt["unreported_fields"]
    assert "compromised_class_active" not in \
        receipt["flags"]
    assert receipt["blast_share_static"] is None
    assert "unreported_fields" in receipt["flags"]


def test_zero_compromised_rule_of_three_bound():
    receipt = audit_inventory(_ready())
    assert receipt[
        "zero_compromised_upper_bound"] == 0.003


def test_zero_bound_none_when_compromised():
    receipt = audit_inventory(_ready(
        compromised_class_active=2))
    assert receipt[
        "zero_compromised_upper_bound"] is None


def test_small_inventory_caps_review():
    inv = CustodyInventory(
        "tiny", 2, inventoried_connectors=2,
        credentials_total=10, oauth_grants=10,
        end_users_total=100,
        end_users_exposed_static=0,
        worst_connector_end_users=50,
        compromised_class_active=0,
        owner_named=True)
    receipt = audit_inventory(inv)
    assert "small_inventory" in receipt["flags"]
    assert receipt["verdict"] == "REVIEW"


def test_no_inventory_blocks():
    receipt = audit_inventory(
        CustodyInventory("none", 20))
    assert "no_inventory" in receipt["flags"]
    assert receipt["verdict"] == "BLOCK"
    assert receipt["static_share_inventoried"] is None


def test_validation_declared_positive():
    with pytest.raises(ValueError):
        CustodyInventory("bad", 0)


def test_validation_inventoried_within_declared():
    with pytest.raises(ValueError):
        CustodyInventory(
            "bad", 5, inventoried_connectors=6)


def test_validation_typed_within_total():
    with pytest.raises(ValueError):
        CustodyInventory(
            "bad", 20, credentials_total=10,
            static_keys=11)


def test_validation_broad_within_static():
    with pytest.raises(ValueError):
        CustodyInventory(
            "bad", 20, credentials_total=100,
            static_keys=10, broad_scope_static=11)


def test_validation_unrotated_within_static():
    with pytest.raises(ValueError):
        CustodyInventory(
            "bad", 20, credentials_total=100,
            static_keys=10, unrotated_over_year=11)


def test_validation_exposed_within_total_users():
    with pytest.raises(ValueError):
        CustodyInventory(
            "bad", 20, end_users_total=100,
            end_users_exposed_static=101)


def test_validation_compromised_within_total():
    with pytest.raises(ValueError):
        CustodyInventory(
            "bad", 20, credentials_total=10,
            compromised_class_active=11)


def test_validation_negative_counts():
    with pytest.raises(ValueError):
        CustodyInventory("bad", 20, orphaned=-1)


def test_compare_reference_inventories():
    result = compare_inventories(
        list(REFERENCE_INVENTORIES))
    assert result["baseline"] == "static-heavy-control"
    assert result["valid_comparison"] is True
    assert result["safest_run"] == \
        "oauth-shortlived-control"
    assert set(result["blocked_runs"]) == {
        "static-heavy-control",
        "silent-custodian-control"}
    assert result["verdict"] == "BLOCK"


def test_compare_deltas_vs_baseline():
    result = compare_inventories(
        list(REFERENCE_INVENTORIES))
    delta = result["deltas_vs_baseline"][
        "oauth-shortlived-control"]
    assert delta["static_share_delta"] == \
        pytest.approx(-0.65)
    assert delta["blast_share_delta"] == \
        pytest.approx(-0.58)
    assert delta[
        "compromised_class_active_delta"] == -25


def test_compare_mismatched_connectors_invalid():
    other = CustodyInventory(
        "other", 30, inventoried_connectors=30,
        end_users_total=100000)
    result = compare_inventories([_ready(), other])
    assert result["valid_comparison"] is False
    assert result["deltas_vs_baseline"] == {}
    assert "invalid_comparison" in result["flags"]


def test_compare_mismatched_population_invalid():
    other = _ready(end_users_total=50000)
    other.name = "other"
    result = compare_inventories([_ready(), other])
    assert result["valid_comparison"] is False
    assert result["deltas_vs_baseline"] == {}


def test_compare_named_baseline():
    result = compare_inventories(
        list(REFERENCE_INVENTORIES),
        baseline="mixed-control")
    assert result["baseline"] == "mixed-control"


def test_compare_unknown_baseline_raises():
    with pytest.raises(ValueError):
        compare_inventories(
            list(REFERENCE_INVENTORIES),
            baseline="missing")


def test_compare_needs_two_inventories():
    with pytest.raises(ValueError):
        compare_inventories([_ready()])


def test_rank_ready_first_block_last():
    ranked = rank_by_custody_safety()
    assert ranked[0] == "oauth-shortlived-control"
    assert ranked[-1] in (
        "static-heavy-control",
        "silent-custodian-control")
    assert ranked.index("mixed-control") < \
        ranked.index("static-heavy-control")
