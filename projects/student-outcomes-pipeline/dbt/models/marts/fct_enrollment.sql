select enrollment_id, student_id, course, term, status, (status = 'completed')::int as completed
from {{ ref('stg_enrollments') }}
