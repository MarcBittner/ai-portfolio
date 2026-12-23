select c.claim_id, i.person_id, c.service_date, c.icd10, c.cpt
from {{ source('raw', 'claims') }} c
join {{ ref('stg_identity') }} i using (source_id)
where c.status <> 'reversed'
