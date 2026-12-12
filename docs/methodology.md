# Technical Methodology

## Unit of analysis
One row per trade reference year x EU reporter x CN8 x CN nomenclature year x scenario. The CN8 scope reference must be unique by code and nomenclature year. EU27_2020 aggregate rows are preserved separately from member-state reporters.

## Trade conversion
Eurostat `QUANTITY_IN_100KG` is converted to tonnes with multiplier 0.1. The raw quantity is retained. Value and mass are joined only when the period and dimensions are identical. Missing quantities remain NULL and are excluded from emissions calculations.

## CN8 mapping
Legal Annex product entries are held as exact codes or legal prefixes and expanded against the official annual CN nomenclature. Each candidate is assigned pending_review. Manual resolution of legal description, scope notes, exclusions and effective date is required before validated status.

## Emissions
For a default-value scenario:

`adjusted_default_intensity = base_default_total_intensity * (1 + default_markup_pct) * scenario_emissions_multiplier`

`embedded_emissions = imported_mass_tonnes * adjusted_default_intensity`

This is a regulatory-default screening approach, not actual factory-specific measurement. Country-of-production and production route must match the relevant official table. The production route must be sourced from the applicable default-value/benchmark reference or verified actual-production evidence. Scenario generation only creates sensitivities for routes present in validated source rows; it does not invent BF/BOF, DRI/EAF or Scrap/EAF alternatives. The CN/product-specific route and benchmark relationship must be preserved.

## Free allocation adjustment
Under Commission Implementing Regulation (EU) 2025/2620:

`SEFA = CBAM_factor * CSCF * default_CBAM_benchmark`

`FAA = SEFA * imported_mass_tonnes`

`certificates_after_FAA = max(embedded_emissions - FAA, 0)`

The engine expects emissions defaults to match goods category, origin, route and effective year. CBAM benchmarks match goods category, production route and effective year; they are not modelled as origin-specific. Factors are model-year-specific. Only inputs marked `record_status=validated` and carrying source references are joined into the model. Inputs pending legal or regulatory review are excluded.

## Carbon price paid in origin
Commission Implementing Regulation (EU) 2026/2498 requires an evidence-based determination of the carbon price effectively paid, including treatment of compensation/rebates, reporting period and currency conversion. The package does not infer a credit from the existence of a carbon policy. It accepts a credit only as a separate, verified certificate-equivalent input. Otherwise the final adjusted cost is NULL and the pre-origin-credit cost is reported separately.

## Certificate price
Official prices are time-period specific. Use the correct period for actual in-period trade. In stress testing a single price anchor may be used, but it must be labelled as an analyst scenario rather than the statutory price applied to all historical shipments.

## Historical versus forward-looking
2022-2025 trade is a historical baseline. Applying definitive-period 2026 or later reference assumptions to those volumes creates a retrospective exposure proxy / counterfactual screen. It does not represent CBAM obligations payable on the historic shipment year.

## Cost labels
- gross_carbon_cost_proxy_eur: embedded emissions x selected certificate price; before free allocation and origin credit.
- cost_after_free_allocation_before_origin_credit_eur: after FAA; before any origin credit.
- adjusted_cbam_cost_estimate_eur: after FAA and a verified origin-price certificate credit. Still an indicative model output, not legal advice or importer-specific compliance calculation.


Where the official default-value reference provides an `OTHER` country fallback, the engine may use it only when no India-specific default applies to the matching goods category, route and model year. The result records the selected country applicability. No non-official fallback is inferred.
