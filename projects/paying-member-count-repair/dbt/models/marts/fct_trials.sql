select
    user_id,
    min(cast(timezone('America/Los_Angeles', timezone('UTC', event_time_utc)) as date)) as trial_date_pacific
from {{ ref('stg_events') }}
where event_type = 'Trial Started'
group by user_id
