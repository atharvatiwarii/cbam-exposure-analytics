from __future__ import annotations

import numpy as np
import pandas as pd

TRADE_REQUIRED = {
    "reference_year",
    "reporter_code",
    "partner_code",
    "flow_code",
    "cn_code",
    "cn_version_year",
    "trade_value_eur",
    "quantity_100kg",
}
SCOPE_REQUIRED = {
    "cn_code",
    "cn_version_year",
    "cbam_covered_flag",
    "mapping_status",
    "aggregated_goods_category",
    "legal_reference",
}
DEFAULT_REQUIRED = {
    "aggregated_goods_category",
    "country_of_production",
    "production_route",
    "base_default_total_tco2e_per_tonne",
    "effective_year_start",
    "effective_year_end",
    "record_status",
    "source_regulation",
    "source_table_reference",
}
BENCH_REQUIRED = {
    "aggregated_goods_category",
    "production_route",
    "default_cbam_benchmark_tco2e_per_tonne",
    "effective_year_start",
    "effective_year_end",
    "record_status",
    "source_regulation",
    "source_table_reference",
}
FACTOR_REQUIRED = {
    "model_year",
    "cbam_factor",
    "cscf",
    "default_markup_pct",
    "record_status",
    "source_reference",
}
SCENARIO_REQUIRED = {
    "scenario_id",
    "scenario_name",
    "model_year",
    "regulatory_reference_date",
    "model_version",
    "production_route",
    "production_route_source_reference",
    "emissions_multiplier",
    "price_multiplier",
    "base_certificate_price_eur_per_tco2e",
    "price_anchor_reference",
    "description",
}


def _require(df, fields, label):
    miss = fields - set(df.columns)
    if miss:
        raise ValueError(f"{label} missing required columns: {sorted(miss)}")


def _numeric(df, cols, label):
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
        if df[c].isna().any():
            raise ValueError(f"{label}.{c} contains missing or non-numeric values")
        if not np.isfinite(df[c]).all():
            raise ValueError(f"{label}.{c} contains non-finite values")


def calculate_exposure(
    trade: pd.DataFrame,
    scope: pd.DataFrame,
    defaults: pd.DataFrame,
    benchmarks: pd.DataFrame,
    factors: pd.DataFrame,
    scenarios: pd.DataFrame,
    origin_credits: pd.DataFrame | None = None,
    partner_code: str = "IN",
    flow_code: str = "IMPORT",
) -> pd.DataFrame:
    """Calculate scenario screening results at trade-row x scenario grain.

    Regulatory sequence implemented for DEFAULT emissions:
      adjusted default intensity = base default total x (1 + applicable mark-up)
      embedded emissions = mass x adjusted default intensity x scenario multiplier
      SEFA = CBAM factor x CSCF x default CBAM benchmark
      FAA = SEFA x imported mass
      certificates after FAA = max(embedded emissions - FAA, 0)

    Origin-country carbon-price credit is applied only when a separate input row
    is marked verified. If no verified credit is supplied, the final adjusted
    cost remains NULL; the model reports the pre-origin-credit cost separately.
    This prevents an unsubstantiated zero-credit assumption becoming a claimed
    legal result. Historical reference years remain retrospective proxies.
    """
    t = trade.copy()
    s = scope.copy()
    d = defaults.copy()
    b = benchmarks.copy()
    f = factors.copy()
    sc = scenarios.copy()
    for df, fields, label in [
        (t, TRADE_REQUIRED, "trade"),
        (s, SCOPE_REQUIRED, "scope"),
        (d, DEFAULT_REQUIRED, "defaults"),
        (b, BENCH_REQUIRED, "benchmarks"),
        (f, FACTOR_REQUIRED, "factors"),
        (sc, SCENARIO_REQUIRED, "scenarios"),
    ]:
        _require(df, fields, label)
    for df in [t, s, d, b]:
        if "cn_code" in df.columns:
            df["cn_code"] = df["cn_code"].astype(str).str.replace(" ", "", regex=False)
    if not t["cn_code"].str.fullmatch(r"\d{8}").all():
        raise ValueError("Trade cn_code values must be exact eight-digit CN strings")
    if not s["cn_code"].str.fullmatch(r"\d{8}").all():
        raise ValueError("Scope cn_code values must be exact eight-digit CN strings")
    t["reference_year"] = pd.to_numeric(t["reference_year"], errors="raise").astype(int)
    t["cn_version_year"] = pd.to_numeric(t["cn_version_year"], errors="raise").astype(int)
    t["reporter_code"] = t["reporter_code"].astype(str)
    t["partner_code"] = t["partner_code"].astype(str)
    t["flow_code"] = t["flow_code"].astype(str).str.upper()
    t = t[(t.partner_code == str(partner_code)) & (t.flow_code == str(flow_code).upper())].copy()
    if t.empty:
        raise ValueError("No trade rows match the configured India/import filter")
    if t.duplicated(
        [
            "reference_year",
            "reporter_code",
            "partner_code",
            "flow_code",
            "cn_code",
            "cn_version_year",
        ]
    ).any():
        raise ValueError("Duplicate trade grain detected; aggregate or resolve before modelling")
    _numeric(t, ["trade_value_eur", "quantity_100kg"], "trade")
    if (t[["trade_value_eur", "quantity_100kg"]] < 0).any().any():
        raise ValueError("Trade value and quantity must be non-negative")
    if ((t["quantity_100kg"] == 0) & (t["trade_value_eur"] > 0)).any():
        raise ValueError(
            "Positive trade value with zero physical quantity must be quarantined, not modelled as zero emissions"
        )
    t["quantity_tonnes"] = t["quantity_100kg"] * 0.1
    t["reporter_aggregation_level"] = np.where(
        t["reporter_code"].eq("EU27_2020"), "EU27_AGGREGATE", "MEMBER_STATE"
    )
    if s.duplicated(["cn_code", "cn_version_year"]).any():
        raise ValueError("Scope mapping must be unique by CN8 and nomenclature year")
    s = s[
        (s.cbam_covered_flag.astype(str).str.lower().isin(["true", "1", "yes"]))
        & (s.mapping_status == "validated")
    ].copy()
    d = d[d.record_status.eq("validated")].copy()
    b = b[b.record_status.eq("validated")].copy()
    f = f[f.record_status.eq("validated")].copy()
    if d.empty:
        raise ValueError("No validated emissions-default rows are available")
    if b.empty:
        raise ValueError("No validated CBAM benchmark rows are available")
    if f.empty:
        raise ValueError("No validated CBAM factor/CSCF rows are available")
    benchmark_key = [
        "aggregated_goods_category",
        "production_route",
        "effective_year_start",
        "effective_year_end",
    ]
    if b.duplicated(benchmark_key).any():
        raise ValueError(
            "CBAM benchmarks must be unique by goods category, route and effective period"
        )
    if s["legal_reference"].fillna("").astype(str).str.strip().eq("").any():
        raise ValueError("Validated scope rows must carry legal_reference")
    if (
        d[["source_regulation", "source_table_reference"]]
        .fillna("")
        .astype(str)
        .apply(lambda c: c.str.strip().eq(""))
        .any()
        .any()
    ):
        raise ValueError("Validated emissions defaults must carry regulation and table references")
    if (
        b[["source_regulation", "source_table_reference"]]
        .fillna("")
        .astype(str)
        .apply(lambda c: c.str.strip().eq(""))
        .any()
        .any()
    ):
        raise ValueError("Validated benchmarks must carry regulation and table references")
    if f["source_reference"].fillna("").astype(str).str.strip().eq("").any():
        raise ValueError("Validated regulatory factors must carry source_reference")
    if (
        sc[["price_anchor_reference", "production_route_source_reference"]]
        .fillna("")
        .astype(str)
        .apply(lambda c: c.str.strip().eq(""))
        .any()
        .any()
    ):
        raise ValueError("Scenarios must carry price-anchor and route-source references")
    x = t.merge(s, on=["cn_code", "cn_version_year"], how="inner", validate="many_to_one")
    if x.empty:
        raise ValueError("No trade rows have a validated CBAM CN8 scope mapping")
    x["_trade_row_id"] = np.arange(len(x))
    if sc.duplicated(["scenario_id"]).any():
        raise ValueError("Scenario IDs must be unique")
    x = x.merge(sc, on=None, how="cross")
    x = x.merge(f, left_on="model_year", right_on="model_year", how="left", validate="many_to_one")
    if x["cbam_factor"].isna().any():
        raise ValueError("Missing CBAM factor / CSCF for one or more model years")
    default_key = [
        "aggregated_goods_category",
        "country_of_production",
        "production_route",
        "effective_year_start",
        "effective_year_end",
    ]
    if d.duplicated(default_key).any():
        raise ValueError(
            "Emissions defaults must be unique by category, origin, route and effective period"
        )
    x = x.merge(
        d,
        on=["aggregated_goods_category", "production_route"],
        how="left",
        suffixes=("", "_default"),
    )
    # Prefer an India-specific default; use the official OTHER fallback only
    # where no India-specific row applies for this category/route/model year.
    x = x[
        x.country_of_production.astype(str).isin(["IN", "OTHER"])
        & (x.model_year >= x.effective_year_start)
        & (x.model_year <= x.effective_year_end)
    ].copy()
    if x.empty:
        raise ValueError(
            "No India-specific or applicable OTHER emissions-default records match category, route and model year"
        )
    if x.duplicated(["_trade_row_id", "scenario_id", "country_of_production"]).any():
        raise ValueError(
            "Overlapping emissions defaults exist for the same origin/category/route/effective year"
        )
    x["_default_country_priority"] = x["country_of_production"].map({"IN": 0, "OTHER": 1})
    x = x.sort_values(
        ["_trade_row_id", "scenario_id", "_default_country_priority"]
    ).drop_duplicates(["_trade_row_id", "scenario_id"], keep="first")
    x = x.drop(columns=["_default_country_priority"])
    x = x.merge(
        b,
        on=["aggregated_goods_category", "production_route"],
        how="left",
        suffixes=("", "_benchmark"),
    )
    x = x[
        (x.model_year >= x.effective_year_start_benchmark)
        & (x.model_year <= x.effective_year_end_benchmark)
    ]
    if x.empty:
        raise ValueError("No CBAM benchmark records match category, route and model year")
    if x.duplicated(["_trade_row_id", "scenario_id"]).any():
        raise ValueError("Benchmarks are not unique at trade-row/scenario grain")
    _numeric(
        x,
        [
            "base_default_total_tco2e_per_tonne",
            "default_cbam_benchmark_tco2e_per_tonne",
            "cbam_factor",
            "cscf",
            "default_markup_pct",
            "emissions_multiplier",
            "price_multiplier",
            "base_certificate_price_eur_per_tco2e",
        ],
        "joined_model_inputs",
    )
    if (
        (
            x[
                [
                    "base_default_total_tco2e_per_tonne",
                    "default_cbam_benchmark_tco2e_per_tonne",
                    "cbam_factor",
                    "cscf",
                    "default_markup_pct",
                    "emissions_multiplier",
                    "price_multiplier",
                    "base_certificate_price_eur_per_tco2e",
                ]
            ]
            < 0
        )
        .any()
        .any()
    ):
        raise ValueError(
            "Emissions, benchmark, regulatory factors and scenario multipliers must be non-negative"
        )
    x["emissions_intensity_tco2e_per_tonne"] = (
        x["base_default_total_tco2e_per_tonne"]
        * (1 + x["default_markup_pct"])
        * x["emissions_multiplier"]
    )
    x["estimated_embedded_emissions_tco2e"] = (
        x["quantity_tonnes"] * x["emissions_intensity_tco2e_per_tonne"]
    )
    x["sefa_tco2e_per_tonne"] = (
        x["cbam_factor"] * x["cscf"] * x["default_cbam_benchmark_tco2e_per_tonne"]
    )
    x["free_allocation_adjustment_tco2e"] = x["sefa_tco2e_per_tonne"] * x["quantity_tonnes"]
    x["certificates_after_free_allocation_tco2e"] = (
        x["estimated_embedded_emissions_tco2e"] - x["free_allocation_adjustment_tco2e"]
    ).clip(lower=0)
    x["certificate_price_eur_per_tco2e"] = (
        x["base_certificate_price_eur_per_tco2e"] * x["price_multiplier"]
    )
    x["gross_carbon_cost_proxy_eur"] = (
        x["estimated_embedded_emissions_tco2e"] * x["certificate_price_eur_per_tco2e"]
    )
    x["cost_after_free_allocation_before_origin_credit_eur"] = (
        x["certificates_after_free_allocation_tco2e"] * x["certificate_price_eur_per_tco2e"]
    )
    x["origin_carbon_price_credit_certificates"] = np.nan
    x["origin_credit_status"] = "not_supplied"
    x["adjusted_cbam_cost_estimate_eur"] = np.nan
    if origin_credits is not None and not origin_credits.empty:
        cr = origin_credits.copy()
        _require(
            cr,
            {
                "reference_year",
                "reporter_code",
                "cn_code",
                "cn_version_year",
                "scenario_id",
                "origin_carbon_price_credit_certificates",
                "credit_status",
                "source_reference",
            },
            "origin_credits",
        )
        cr["cn_code"] = cr["cn_code"].astype(str).str.replace(" ", "", regex=False)
        if not cr["cn_code"].str.fullmatch(r"\d{8}").all():
            raise ValueError("Origin-credit cn_code values must be exact eight-digit CN strings")
        cr["reporter_code"] = cr["reporter_code"].astype(str)
        cr = cr.rename(
            columns={
                "origin_carbon_price_credit_certificates": "_incoming_origin_credit_certificates"
            }
        )
        if cr.duplicated(
            ["reference_year", "reporter_code", "cn_code", "cn_version_year", "scenario_id"]
        ).any():
            raise ValueError("Duplicate origin credit records")
        x = x.merge(
            cr,
            on=["reference_year", "reporter_code", "cn_code", "cn_version_year", "scenario_id"],
            how="left",
            suffixes=("", "_credit"),
        )
        verified = x["credit_status"].eq("verified")
        vals = pd.to_numeric(x["_incoming_origin_credit_certificates"], errors="coerce")
        invalid = verified & (
            vals.isna()
            | (vals < 0)
            | x["source_reference"].fillna("").astype(str).str.strip().eq("")
        )
        if invalid.any():
            raise ValueError(
                "Verified origin credits must have non-negative numeric certificate-equivalent values and a source_reference"
            )
        x.loc[verified, "origin_credit_status"] = "verified"
        x.loc[verified, "origin_carbon_price_credit_certificates"] = vals[verified]
        x.loc[verified, "adjusted_cbam_cost_estimate_eur"] = (
            x.loc[verified, "certificates_after_free_allocation_tco2e"] - vals[verified]
        ).clip(lower=0) * x.loc[verified, "certificate_price_eur_per_tco2e"]
    x["default_country_applicability"] = x["country_of_production"]
    x["emissions_basis"] = "official_default_value_screening"
    x["analysis_type"] = np.where(
        x["reference_year"] < x["model_year"], "historical_counterfactual", "model_year_screening"
    )
    keep = [
        "reference_year",
        "model_year",
        "regulatory_reference_date",
        "model_version",
        "analysis_type",
        "emissions_basis",
        "reporter_code",
        "reporter_aggregation_level",
        "partner_code",
        "flow_code",
        "cn_code",
        "cn_version_year",
        "aggregated_goods_category",
        "production_route",
        "trade_value_eur",
        "quantity_tonnes",
        "default_country_applicability",
        "base_default_total_tco2e_per_tonne",
        "default_markup_pct",
        "emissions_multiplier",
        "emissions_intensity_tco2e_per_tonne",
        "estimated_embedded_emissions_tco2e",
        "default_cbam_benchmark_tco2e_per_tonne",
        "cbam_factor",
        "cscf",
        "sefa_tco2e_per_tonne",
        "free_allocation_adjustment_tco2e",
        "certificates_after_free_allocation_tco2e",
        "certificate_price_eur_per_tco2e",
        "gross_carbon_cost_proxy_eur",
        "cost_after_free_allocation_before_origin_credit_eur",
        "origin_carbon_price_credit_certificates",
        "origin_credit_status",
        "adjusted_cbam_cost_estimate_eur",
        "scenario_id",
        "scenario_name",
        "price_anchor_reference",
        "production_route_source_reference",
        "description",
        "source_regulation",
        "source_table_reference",
        "source_regulation_benchmark",
        "source_table_reference_benchmark",
    ]
    x = x.rename(
        columns={
            "source_regulation_benchmark": "benchmark_regulation_reference",
            "source_table_reference_benchmark": "benchmark_source_table_reference",
        }
    )
    keep = [c for c in keep if c in x.columns]
    return (
        x[keep]
        .sort_values(["reference_year", "reporter_code", "cn_code", "scenario_id"])
        .reset_index(drop=True)
    )
