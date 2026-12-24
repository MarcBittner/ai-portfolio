with first_visit as (
    select r.request_id, min(v.started_at) as seen_at
    from {{ ref('stg_requests') }} r
    join {{ ref('stg_visits') }} v
        on v.request_id = r.request_id and v.started_at >= r.requested_at
    group by 1
)

select
    r.request_id,
    r.patient_key,
    r.market,
    r.service_line,
    r.requested_at,
    f.seen_at,
    round(date_diff('minute', r.requested_at, f.seen_at) / 60.0, 1) as hours_to_care,
    coalesce(date_diff('minute', r.requested_at, f.seen_at) <= 48 * 60, false) as within_48h
from {{ ref('stg_requests') }} r
left join first_visit f using (request_id)
