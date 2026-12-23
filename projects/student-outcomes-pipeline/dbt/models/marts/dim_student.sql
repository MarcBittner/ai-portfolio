select distinct student_id, first_name, last_name, email, birth_date, university, directory_opt_out
from {{ ref('stg_enrollments') }}
