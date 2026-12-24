select
    visit_id,
    patient_id,
    advocate_id,
    cast(visit_date as date) as visit_date,
    lower(status) as status,
    cast(minutes as integer) as minutes,
    note
from {{ source('raw', 'visits') }}
