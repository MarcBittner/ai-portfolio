select
    patient_key,
    count(*) as claim_lines,
    sum(amount) filter (where status = 'paid') as paid_amount,
    count(*) filter (where status = 'denied') as denied_lines
from {{ ref('stg_claims') }}
group by 1
