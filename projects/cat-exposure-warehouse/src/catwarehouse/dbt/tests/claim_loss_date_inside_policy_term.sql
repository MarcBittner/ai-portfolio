select c.claim_id from {{ ref('int_claims') }} c
join {{ ref('int_policies') }} p using (policy_id)
where c.loss_date < p.effective_date or c.loss_date >= p.expiry_date
