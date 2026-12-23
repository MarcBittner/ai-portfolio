with per_student as (
    select student_id, avg(present::int) as attendance_rate
    from {{ ref('stg_attendance') }}
    group by 1
)

select e.course, e.term, count(*) as students,
       round(100.0 * avg(a.attendance_rate), 1) as attendance_pct,
       round(100.0 * avg(e.completed) filter (where a.attendance_rate >= 0.75), 1) as completion_pct_regulars,
       round(100.0 * avg(e.completed) filter (where a.attendance_rate < 0.75), 1) as completion_pct_others
from {{ ref('fct_enrollment') }} e
join per_student a using (student_id)
group by 1, 2
