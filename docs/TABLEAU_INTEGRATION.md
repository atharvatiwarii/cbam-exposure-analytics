# Tableau Integration Specification

Connect to `data/published/cbam_steel_exposure_by_cn8_scenario.csv` or DuckDB marts after successful pipeline execution. For the legacy trade workbook, retain existing annual/monthly charts, but label them HS 7208 descriptive trade analysis, not CN8-level CBAM liability.

## Recommended data sources
- `steel_trade_annual_2022_2025.csv`: historical aggregate HS7208 annual descriptive analysis.
- `steel_trade_monthly_2025.csv`: monthly descriptive pattern.
- `cbam_steel_exposure_by_cn8_scenario.csv`: CN8-level screening model output.
- DuckDB `mart_exposure_by_product` and `mart_exposure_by_scenario`: Tableau mart tables after dbt build.

## Dashboard 1 - Executive Overview
KPI tiles: in-scope trade value, imported mass, estimated embedded emissions, gross cost proxy, cost after free allocation, adjusted cost (show only if verified credit completeness is 100%). Add scope coverage % and a data-quality status indicator.

## Dashboard 2 - Trade Intelligence
Annual import value/mass; monthly trends; reporter breakdown; CN8 product mix; India share of EU imports if all-partner denominator data has been sourced. Keep EU aggregate separate; add a visible reporter_aggregation_level filter and never total EU27_2020 together with its member-state rows.

## Dashboard 3 - Product Scope
CN8 product list, product description, CBAM status, scope legal reference, nomenclature year and unresolved mapping count.

## Dashboard 4 - Emissions Intelligence
Default emissions by CN/category and route, default mark-up by model year, estimated embedded emissions and assumptions. Distinguish default from verified actual values.

## Dashboard 5 - Cost Exposure
Gross carbon-cost proxy, free-allocation reduction, pre-origin-credit cost and adjusted cost where available. Use tooltips to show formula and source references.

## Dashboard 6 - Scenario Analysis
Compare source-supported production-route x low/central/high multiplier combinations. Only offer routes present in validated official or verified actual-production inputs. Show scenario assumptions clearly; do not present as forecasts.

## Dashboard 7 - Data Quality and Methodology
Source update dates, completeness, unmapped/ambiguous CN codes, missing quantity, duplicate grain checks, reporter coverage and model vintage.

## Formatting rules
Use EUR, tonnes and tCO2e consistently. Use descriptive title and subtitle. Label historical application of definitive-period rules as retrospective/counterfactual. Do not use adjusted cost when source-credit completeness is missing. Keep a visible disclaimer: indicative analytical screening only; not legal CBAM liability.
