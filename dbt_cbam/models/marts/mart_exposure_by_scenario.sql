select
    scenario_id,
    any_value(scenario_name) as scenario_name,
    any_value(model_year) as model_year,
    any_value(regulatory_reference_date) as regulatory_reference_date,
    any_value(model_version) as model_version,
    any_value(analysis_type) as analysis_type,
    any_value(production_route) as production_route,
    reporter_aggregation_level,
    count(*) as product_reporter_rows,
    sum(quantity_tonnes) as imported_mass_tonnes,
    sum(estimated_embedded_emissions_tco2e) as estimated_embedded_emissions_tco2e,
    sum(gross_carbon_cost_proxy_eur) as gross_carbon_cost_proxy_eur,
    sum(cost_after_free_allocation_before_origin_credit_eur) as cost_after_free_allocation_before_origin_credit_eur,
    case when count(adjusted_cbam_cost_estimate_eur)=count(*)
         then sum(adjusted_cbam_cost_estimate_eur) else null end as adjusted_cbam_cost_estimate_eur,
    count(*) filter (where adjusted_cbam_cost_estimate_eur is null) as rows_without_verified_origin_credit
from {{ ref('stg_exposure') }}
group by scenario_id, reporter_aggregation_level
