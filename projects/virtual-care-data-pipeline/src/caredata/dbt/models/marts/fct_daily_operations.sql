select
    cast(requested_at as date) as day,
    service_line,
    count(*) as requests,
    count(seen_at) as seen,
    round(median(hours_to_care), 1) as median_hours,
    round(100.0 * count(*) filter (where within_48h) / count(*), 1) as pct_within_48h
from {{ ref('fct_time_to_care') }}
group by 1, 2
