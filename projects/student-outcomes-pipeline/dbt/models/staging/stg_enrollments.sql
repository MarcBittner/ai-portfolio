select
    enrollment_id,
    student_id,
    first_name,
    last_name,
    lower(trim(email)) as email,
    birth_date,
    university,
    course,
    term,
    status,
    directory_opt_out
from {{ source('raw', 'enrollments') }}
