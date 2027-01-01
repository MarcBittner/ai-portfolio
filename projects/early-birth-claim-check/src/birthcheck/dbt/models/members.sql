-- Who is a member from which day. The one choice the reader makes is member_from.
{% set how = var('member_from') %}
{% if how not in ['signup', 'first_talk', 'third_talk'] %}
    {{ exceptions.raise_compiler_error("member_from must be signup, first_talk or third_talk") }}
{% endif %}
with days as (
{% if how == 'signup' %}
    select person_id, signup_date as day from {{ source('raw', 'raw_signups') }}
{% else %}
    -- The day of the talk, not the day somebody typed it in.
    select person_id, talk_date as day from {{ source('raw', 'raw_talks') }}
{% endif %}
),

in_pregnancy as (
    select
        p.plan,
        p.person_id,
        p.preg_no,
        d.day - p.start_date as member_day,
        row_number() over (partition by p.plan, p.person_id, p.preg_no order by d.day) as nth
    from {{ ref('pregnancies') }} as p
    inner join days as d
        on p.person_id = d.person_id and d.day >= p.start_date
            and d.day < coalesce(p.end_date, p.start_date + 310)
)

select plan, person_id, preg_no, member_day, member_day // 7 as member_week
from in_pregnancy
where nth = {{ 3 if how == 'third_talk' else 1 }}
order by plan, person_id, preg_no
