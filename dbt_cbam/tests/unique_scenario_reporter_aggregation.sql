select scenario_id, reporter_aggregation_level, count(*) as row_count
from {{ ref('mart_exposure_by_scenario') }}
group by scenario_id, reporter_aggregation_level
having count(*) > 1
