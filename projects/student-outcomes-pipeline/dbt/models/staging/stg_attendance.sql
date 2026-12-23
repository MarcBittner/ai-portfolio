select student_id, session_date, present
from {{ source('raw', 'attendance') }}
