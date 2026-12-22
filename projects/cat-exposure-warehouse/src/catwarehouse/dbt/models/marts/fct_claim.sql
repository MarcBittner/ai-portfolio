select c.claim_id, c.policy_id, p.peril, p.cat_zone, c.loss_date, c.status, c.paid, c.case_reserve,
    (c.paid + c.case_reserve)::decimal(14, 2) as incurred
from {{ ref('int_claims') }} c
join {{ ref('dim_policy') }} p using (policy_id)
