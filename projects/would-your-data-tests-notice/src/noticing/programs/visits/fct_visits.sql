-- One row per home visit that took place, for families in the program.
select
    v.visit_id,
    v.family_id,
    f.county_name,
    v.visited_on,
    v.minutes
from {{ source('raw_visits') }} as v
join {{ source('raw_families') }} as f on f.family_id = v.family_id
where v.outcome = 'completed'
  and f.enrolled_on <= v.visited_on
