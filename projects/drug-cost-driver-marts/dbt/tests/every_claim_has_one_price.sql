select c.claim_id, count(f.claim_id) as matches
from {{ source('raw', 'claims') }} c
left join {{ ref('fct_claim_fills') }} f on f.claim_id = c.claim_id
group by 1
having count(f.claim_id) <> 1
