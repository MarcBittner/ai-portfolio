select
    c.claim_id,
    p.patient_key,
    cast(c.service_date as date) as service_date,
    cast(c.received_at as timestamp) as received_at,
    cast(c.amount as decimal(10, 2)) as amount,
    c.status
from {{ source('raw', 'claims') }} c
left join {{ ref('stg_patients') }} p using (member_id)
