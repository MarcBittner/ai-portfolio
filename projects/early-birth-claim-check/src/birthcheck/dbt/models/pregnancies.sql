-- Which birth belongs to which pregnancy. Days and weeks count from the latest dating of the pregnancy.
with flagged as (
    select
        plan, person_id, recorded_on, start_date,
        -- Two datings more than 60 days apart are two pregnancies; closer ones are a correction.
        case when start_date - lag(start_date) over (partition by plan, person_id order by start_date) <= 60
            then 0 else 1 end as is_new
    from {{ source('raw', 'raw_dating') }}
),

numbered as (
    select
        *,
        sum(is_new) over (
            partition by plan, person_id order by start_date rows between unbounded preceding and current row
        ) as preg_no
    from flagged
),

dated as (
    select plan, person_id, preg_no::integer as preg_no, start_date
    from numbered
    qualify row_number() over (partition by plan, person_id, preg_no order by recorded_on desc) = 1
),

ended as (
    select d.plan, d.person_id, d.preg_no, min(e.end_date) as end_date
    from dated as d
    inner join {{ source('raw', 'raw_endings') }} as e
        on d.plan = e.plan and d.person_id = e.person_id and e.end_date - d.start_date between 28 and 310
    where not exists (
        select 1 from dated as later
        where later.plan = d.plan and later.person_id = d.person_id and later.preg_no > d.preg_no
            and e.end_date - later.start_date >= 28
    )
    group by d.plan, d.person_id, d.preg_no
)

select
    d.plan,
    d.person_id,
    d.preg_no,
    d.start_date,
    e.end_date,
    e.end_date - d.start_date as end_day,
    (e.end_date - d.start_date) // 7 as end_week,
    case
        when e.end_date is null then 'not known'
        when (e.end_date - d.start_date) // 7 < 20 then 'ended before week 20'
        else 'birth'
    end as outcome,
    greatest(0, c.start_date - d.start_date) as cover_from,
    c.end_date - d.start_date as cover_to
from dated as d
inner join {{ source('raw', 'raw_coverage') }} as c on d.plan = c.plan and d.person_id = c.person_id
left join ended as e on d.plan = e.plan and d.person_id = e.person_id and d.preg_no = e.preg_no
order by d.plan, d.person_id, d.preg_no
