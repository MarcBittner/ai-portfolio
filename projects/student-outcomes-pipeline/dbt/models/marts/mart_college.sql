select s.university, count(distinct s.student_id) as students,
       count(distinct m.student_id) as matched,
       count(distinct m.student_id) filter (where m.enrolled) as still_enrolled
from {{ ref('dim_student') }} s
left join {{ ref('int_clearinghouse_match') }} m using (student_id)
group by 1
