-- Freshness: each feed must have loaded in the last 24 hours.
with feeds as (
    select 'orders' as feed, max(loaded_at) as loaded_at from {{ source('raw', 'orders') }}
    union all
    select 'factory shipments', max(loaded_at) from {{ source('raw', 'shipments') }}
)
select f.feed, f.loaded_at
from feeds f, {{ source('raw', 'clock') }} c
where f.loaded_at < c.checked_at - interval 24 hour
