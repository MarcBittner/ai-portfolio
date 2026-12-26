-- Families that had four visits or more: the measure the funding depends on.
with per_family as (
    select county_name, family_id, count(*) as visits
    from {{ ref('fct_visits') }}
    group by county_name, family_id
)
select
    county_name,
    sum(visits) as visits,
    count(*) filter (where visits >= 4) as families_on_track
from per_family
group by county_name
