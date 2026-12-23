select s.university, e.course, e.term, count(*) as students, sum(e.completed) as completed,
       round(100.0 * sum(e.completed) / count(*), 1) as completion_pct
from {{ ref('fct_enrollment') }} e
join {{ ref('dim_student') }} s using (student_id)
group by 1, 2, 3
