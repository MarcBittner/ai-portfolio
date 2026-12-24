select
    w.reading_id,
    p.patient_key,
    cast(w.taken_at as timestamp) as taken_at,
    cast(w.resting_hr as integer) as resting_hr,
    cast(w.steps as integer) as steps
from {{ source('raw', 'wearable') }} w
left join {{ ref('stg_patients') }} p using (member_id)
