-- Every feed must have loaded in the last 24 hours.
select feed, loaded_at
from {{ source('raw', 'feed_loads') }}
where loaded_at < checked_at - interval 24 hour
