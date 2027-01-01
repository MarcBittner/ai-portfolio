-- One row for each infusion that was due, from the member's own rhythm, up to the end of the quarter reported on.
with steps as (select unnest(range(0, 60)) as k)
select a.rep, a.day, m.member_id, m.employer_id, m.medicine,
    cast(m.move_day + cast(k * m.rhythm_days as integer) as date) as due_day, m.rhythm_days
from {{ source('raw', 'members') }} m
cross join {{ source('raw', 'as_of') }} a
cross join steps
where m.move_day is not null and not m.needs_hospital
    and m.move_day + cast(k * m.rhythm_days as integer) <= least(a.day, date '2026-09-30')
