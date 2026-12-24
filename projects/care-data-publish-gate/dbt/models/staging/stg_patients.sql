select
    patient_id,
    trim(full_name) as full_name,
    cast(birth_date as date) as birth_date,
    phone,
    member_id,
    upper(state) as state
from {{ source('raw', 'patients') }}
