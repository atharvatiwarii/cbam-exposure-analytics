select
    model_year,
    any_value(regulatory_reference_date) as regulatory_reference_date,
    any_value(model_version) as model_version,
    any_value(analysis_type) as analysis_type,
    reference_year,
    reporter_code,
    reporter_aggregation_level,
    cn_code,
    cn_version_year,
    scenario_id,
    production_route,
    sum(quantity_tonnes) as quantity_tonnes,
    sum(estimated_embedded_emissions_tco2e) as estimated_embedded_emissions_tco2e,
    sum(gross_carbon_cost_proxy_eur) as gross_carbon_cost_proxy_eur,
    sum(cost_after_free_allocation_before_origin_credit_eur) as cost_after_free_allocation_before_origin_credit_eur,
    case when count(adjusted_cbam_cost_estimate_eur)=count(*)
         then sum(adjusted_cbam_cost_estimate_eur) else null end as adjusted_cbam_cost_estimate_eur
from {{ ref('stg_exposure') }}
group by all
