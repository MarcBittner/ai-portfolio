select visit_id, patient_id, advocate_id, visit_date, status, minutes
from {{ ref('stg_visits') }}
