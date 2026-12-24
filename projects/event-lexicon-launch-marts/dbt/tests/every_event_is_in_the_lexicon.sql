select e.event_name, count(*) as events
from {{ ref('stg_mixpanel__events') }} as e
left join {{ ref('event_lexicon') }} as l on l.event_name = e.event_name
where l.event_name is null
group by e.event_name
