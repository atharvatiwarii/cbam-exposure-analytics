import pandas as pd
import pytest

from cbam_analytics.engine import calculate_exposure
from cbam_analytics.mapping import build_cn8_scope
from cbam_analytics.quality import partition_trade_for_exposure
from cbam_analytics.scenarios import generate_scenario_grid


def inputs():
    trade = pd.DataFrame(
        [
            {
                "reference_year": 2025,
                "reporter_code": 33,
                "partner_code": "IN",
                "flow_code": "IMPORT",
                "cn_code": "72081000",
                "cn_version_year": 2025,
                "trade_value_eur": 1000000.0,
                "quantity_100kg": 10000.0,
            }
        ]
    )
    scope = pd.DataFrame(
        [
            {
                "cn_code": "72081000",
                "cn_version_year": 2025,
                "cbam_covered_flag": True,
                "mapping_status": "validated",
                "aggregated_goods_category": "STEEL_FLAT",
                "legal_reference": "TEST_ONLY",
            }
        ]
    )
    defaults = pd.DataFrame(
        [
            {
                "aggregated_goods_category": "STEEL_FLAT",
                "country_of_production": "IN",
                "production_route": "BF/BOF",
                "base_default_total_tco2e_per_tonne": 2.0,
                "effective_year_start": 2026,
                "effective_year_end": 2030,
                "record_status": "validated",
                "source_regulation": "TEST_ONLY",
                "source_table_reference": "TEST_TABLE",
            }
        ]
    )
    benchmarks = pd.DataFrame(
        [
            {
                "aggregated_goods_category": "STEEL_FLAT",
                "production_route": "BF/BOF",
                "default_cbam_benchmark_tco2e_per_tonne": 1.0,
                "effective_year_start": 2026,
                "effective_year_end": 2030,
                "record_status": "validated",
                "source_regulation": "TEST_ONLY",
                "source_table_reference": "TEST_BM",
            }
        ]
    )
    factors = pd.DataFrame(
        [
            {
                "model_year": 2026,
                "cbam_factor": 0.975,
                "cscf": 1.0,
                "default_markup_pct": 0.10,
                "record_status": "validated",
                "source_reference": "TEST_FACTOR",
            }
        ]
    )
    scenarios = pd.DataFrame(
        [
            {
                "scenario_id": "test",
                "scenario_name": "test",
                "model_year": 2026,
                "regulatory_reference_date": "2026-12-12",
                "model_version": "1.0.0",
                "production_route": "BF/BOF",
                "emissions_multiplier": 1.0,
                "price_multiplier": 1.0,
                "base_certificate_price_eur_per_tco2e": 80.0,
                "price_anchor_reference": "TEST_PRICE",
                "production_route_source_reference": "TEST_ONLY | TEST_ROUTE",
                "description": "Synthetic unit-test inputs only",
            }
        ]
    )
    return trade, scope, defaults, benchmarks, factors, scenarios


def test_default_emissions_markup_and_tonnes():
    out = calculate_exposure(*inputs())
    assert out.loc[0, "quantity_tonnes"] == pytest.approx(1000)
    assert out.loc[0, "emissions_intensity_tco2e_per_tonne"] == pytest.approx(2.2)
    assert out.loc[0, "estimated_embedded_emissions_tco2e"] == pytest.approx(2200)
    assert out.loc[0, "regulatory_reference_date"] == "2026-12-12"
    assert out.loc[0, "model_version"] == "1.0.0"
    assert out.loc[0, "analysis_type"] == "historical_counterfactual"


def test_sefa_and_free_allocation_formula():
    out = calculate_exposure(*inputs())
    assert out.loc[0, "sefa_tco2e_per_tonne"] == pytest.approx(0.975)
    assert out.loc[0, "free_allocation_adjustment_tco2e"] == pytest.approx(975)
    assert out.loc[0, "certificates_after_free_allocation_tco2e"] == pytest.approx(1225)


def test_gross_and_after_faa_cost():
    out = calculate_exposure(*inputs())
    assert out.loc[0, "gross_carbon_cost_proxy_eur"] == pytest.approx(176000)
    assert out.loc[0, "cost_after_free_allocation_before_origin_credit_eur"] == pytest.approx(98000)
    assert pd.isna(out.loc[0, "adjusted_cbam_cost_estimate_eur"])


def test_verified_origin_credit_reduces_adjusted_cost():
    credit = pd.DataFrame(
        [
            {
                "reference_year": 2025,
                "reporter_code": 33,
                "cn_code": "72081000",
                "cn_version_year": 2025,
                "scenario_id": "test",
                "origin_carbon_price_credit_certificates": 100.0,
                "credit_status": "verified",
                "source_reference": "CERTIFIED_EVIDENCE",
            }
        ]
    )
    out = calculate_exposure(*inputs(), origin_credits=credit)
    assert out.loc[0, "adjusted_cbam_cost_estimate_eur"] == pytest.approx(90000)


def test_unverified_origin_credit_does_not_apply():
    credit = pd.DataFrame(
        [
            {
                "reference_year": 2025,
                "reporter_code": 33,
                "cn_code": "72081000",
                "cn_version_year": 2025,
                "scenario_id": "test",
                "origin_carbon_price_credit_certificates": 100.0,
                "credit_status": "pending",
                "source_reference": "PENDING",
            }
        ]
    )
    out = calculate_exposure(*inputs(), origin_credits=credit)
    assert pd.isna(out.loc[0, "adjusted_cbam_cost_estimate_eur"])


def test_pending_scope_mapping_fails_closed():
    args = list(inputs())
    args[1].loc[0, "mapping_status"] = "pending_review"
    with pytest.raises(ValueError, match="No trade rows have a validated"):
        calculate_exposure(*args)


def test_aggregate_and_member_reporter_grain_duplicate_detected():
    args = list(inputs())
    extra = args[0].copy()
    extra["reporter_code"] = "EU27_2020"
    args[0] = pd.concat([args[0], extra], ignore_index=True)
    # Aggregate is not summed; model keeps reporter grain distinct.
    out = calculate_exposure(*args)
    assert set(out.reporter_code.astype(str)) == {"33", "EU27_2020"}
    assert set(out.reporter_aggregation_level) == {"MEMBER_STATE", "EU27_AGGREGATE"}
    assert out.groupby("reporter_aggregation_level").trade_value_eur.sum().to_dict() == {
        "EU27_AGGREGATE": 1000000.0,
        "MEMBER_STATE": 1000000.0,
    }


def test_duplicate_mapping_rejected():
    args = list(inputs())
    args[1] = pd.concat([args[1], args[1]], ignore_index=True)
    with pytest.raises(ValueError, match="Scope mapping must be unique"):
        calculate_exposure(*args)


def test_scenario_grid_has_nine_explicit_sensitivities():
    routes = ["BF/BOF", "DRI/EAF", "Scrap/EAF"]
    refs = {r: "Synthetic test route reference" for r in routes}
    grid = generate_scenario_grid(
        82.32,
        production_routes=routes,
        route_source_references=refs,
        regulatory_reference_date="2026-12-12",
    )
    assert len(grid) == 9
    assert set(grid.production_route) == set(routes)
    assert grid.base_certificate_price_eur_per_tco2e.eq(82.32).all()


def test_scenario_grid_requires_price_anchor():
    with pytest.raises(ValueError):
        generate_scenario_grid(
            0,
            production_routes=["BF/BOF"],
            route_source_references={"BF/BOF": "TEST"},
            regulatory_reference_date="2026-12-12",
        )


def test_scenario_grid_requires_source_supported_route():
    with pytest.raises(ValueError, match="Supply at least one route"):
        generate_scenario_grid(82.32, regulatory_reference_date="2026-12-12")


def test_unvalidated_regulatory_inputs_are_not_used():
    args = list(inputs())
    args[2].loc[0, "record_status"] = "pending_review"
    with pytest.raises(ValueError, match="No validated emissions-default"):
        calculate_exposure(*args)


def test_cn_prefix_mapping_expands_by_year_and_starts_pending():
    nom = pd.DataFrame(
        [
            {"cn_code": "72081000", "cn_version_year": 2025, "cn_description": "test"},
            {"cn_code": "72082000", "cn_version_year": 2025, "cn_description": "test2"},
            {"cn_code": "72081000", "cn_version_year": 2026, "cn_description": "next year"},
        ]
    )
    pref = pd.DataFrame(
        [
            {
                "legal_cn_prefix": "7208",
                "aggregated_goods_category": "STEEL_FLAT",
                "legal_reference": "Annex I",
            }
        ]
    )
    out = build_cn8_scope(nom, pref)
    assert len(out) == 3
    assert set(out.mapping_status) == {"pending_review"}


def test_cn_overlapping_prefixes_raise():
    nom = pd.DataFrame([{"cn_code": "72081000", "cn_version_year": 2025, "cn_description": "test"}])
    pref = pd.DataFrame(
        [
            {"legal_cn_prefix": "7208", "aggregated_goods_category": "A", "legal_reference": "A"},
            {
                "legal_cn_prefix": "72081000",
                "aggregated_goods_category": "B",
                "legal_reference": "B",
            },
        ]
    )
    with pytest.raises(ValueError, match="Overlapping legal prefixes"):
        build_cn8_scope(nom, pref)


def test_positive_trade_value_with_zero_quantity_is_quarantined():
    args = list(inputs())
    args[0].loc[0, "quantity_100kg"] = 0
    with pytest.raises(ValueError, match="zero physical quantity"):
        calculate_exposure(*args)


def test_trade_cn_code_must_be_exact_eight_digits():
    args = list(inputs())
    args[0].loc[0, "cn_code"] = "7208"
    with pytest.raises(ValueError, match="eight-digit CN"):
        calculate_exposure(*args)


def test_trade_quality_partitions_missing_and_zero_quantity_rows():
    frame = pd.DataFrame(
        [
            {
                "reference_year": 2025,
                "reporter_code": "33",
                "partner_code": "IN",
                "flow_code": "IMPORT",
                "cn_code": "72081000",
                "cn_version_year": 2025,
                "trade_value_eur": 100.0,
                "quantity_100kg": 10.0,
            },
            {
                "reference_year": 2025,
                "reporter_code": "33",
                "partner_code": "IN",
                "flow_code": "IMPORT",
                "cn_code": "72082000",
                "cn_version_year": 2025,
                "trade_value_eur": 200.0,
                "quantity_100kg": None,
            },
            {
                "reference_year": 2025,
                "reporter_code": "33",
                "partner_code": "IN",
                "flow_code": "IMPORT",
                "cn_code": "72083000",
                "cn_version_year": 2025,
                "trade_value_eur": 300.0,
                "quantity_100kg": 0.0,
            },
        ]
    )
    eligible, excluded = partition_trade_for_exposure(frame)
    assert len(eligible) == 1
    assert len(excluded) == 2
    assert set(excluded.exclusion_reason.str.split(";").explode()) == {
        "quantity_missing_or_non_numeric",
        "positive_value_with_zero_quantity",
    }


def test_other_country_default_fallback_is_used_when_india_specific_missing():
    args = list(inputs())
    args[2].loc[0, "country_of_production"] = "OTHER"
    out = calculate_exposure(*args)
    assert out.loc[0, "emissions_intensity_tco2e_per_tonne"] == pytest.approx(2.2)


def test_india_specific_default_takes_precedence_over_other_fallback():
    args = list(inputs())
    fallback = args[2].copy()
    fallback["country_of_production"] = "OTHER"
    fallback["base_default_total_tco2e_per_tonne"] = 3.0
    args[2] = pd.concat([args[2], fallback], ignore_index=True)
    out = calculate_exposure(*args)
    assert out.loc[0, "emissions_intensity_tco2e_per_tonne"] == pytest.approx(2.2)
