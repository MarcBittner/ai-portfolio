select
    r.request_id,
    p.patient_key,
    p.market,
    r.service_line,
    cast(r.requested_at as timestamp) as requested_at
from {{ source('raw', 'requests') }} r
left join {{ ref('stg_patients') }} p using (member_id)
