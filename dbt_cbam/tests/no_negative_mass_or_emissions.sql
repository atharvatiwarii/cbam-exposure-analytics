select * from {{ ref('stg_exposure') }}
where quantity_tonnes < 0 or estimated_embedded_emissions_tco2e < 0
