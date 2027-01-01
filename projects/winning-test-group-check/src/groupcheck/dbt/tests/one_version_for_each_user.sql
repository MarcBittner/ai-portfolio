-- Fails for each user who was shown both versions.
select user_id
from {{ source('app', 'raw_events') }}
where event = 'version_shown'
group by user_id
having count(distinct version) > 1
