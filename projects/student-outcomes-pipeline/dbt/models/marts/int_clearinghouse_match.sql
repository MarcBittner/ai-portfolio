with candidates as (
    select c.record_id, c.college, c.enrolled, s.student_id,
           count(s.student_id) over (partition by c.record_id) as candidate_count
    from {{ ref('stg_clearinghouse') }} c
    left join {{ ref('dim_student') }} s
      on lower(s.first_name) = c.first_name
     and lower(s.last_name) = c.last_name
     and s.birth_date = c.birth_date
)

select
    record_id,
    college,
    enrolled,
    case when candidate_count = 1 then student_id end as student_id,
    case candidate_count when 0 then 'no match' when 1 then 'matched' else 'needs review' end as match_status
from candidates
qualify row_number() over (partition by record_id order by student_id) = 1
