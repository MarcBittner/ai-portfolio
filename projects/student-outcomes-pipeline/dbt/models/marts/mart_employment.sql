select s.university, count(distinct s.student_id) as students,
       count(distinct s.student_id) filter (where j.email is not null) as with_job_record
from {{ ref('dim_student') }} s
left join {{ ref('stg_employment') }} j using (email)
group by 1
