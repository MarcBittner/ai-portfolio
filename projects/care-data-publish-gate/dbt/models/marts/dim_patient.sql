select patient_id, full_name, birth_date, phone, member_id, state
from {{ ref('stg_patients') }}
