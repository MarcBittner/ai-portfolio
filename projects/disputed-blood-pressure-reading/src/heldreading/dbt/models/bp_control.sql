-- The quality number: one row per patient. A small version of the federal measure CMS165.
with population as (
    select patient from raw_patients
    where has_high_blood_pressure and 2026 - year(birth_date) between 18 and 85
),
countable as (
    select * from {{ ref('readings') }}
    where used and setting <> 'emergency' and year(day) = 2026
),
latest as (
    select patient, max(day) as day from countable group by patient
),
that_day as (
    -- several readings on one day: the lowest upper and the lowest lower number
    select patient, day, count(*) as readings,
        min(systolic) as systolic, min(diastolic) as diastolic, bool_or(held) as held
    from countable join latest using (patient, day)
    group by patient, day
)
select
    p.patient::varchar as patient,
    t.day::date as reading_day,
    case when not t.held then t.systolic end::integer as systolic,
    case when not t.held then t.diastolic end::integer as diastolic,
    case
        when coalesce(t.readings, 0) = 0 then 'not_controlled'
        when t.held then 'waits'
        when t.systolic < 140 and t.diastolic < 90 then 'controlled'
        else 'not_controlled'
    end::varchar as result
from population p
left join that_day t using (patient)
