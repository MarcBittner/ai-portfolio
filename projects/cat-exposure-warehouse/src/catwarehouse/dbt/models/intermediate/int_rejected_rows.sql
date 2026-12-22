with policies as (
    select * from {{ ref('stg_policy_admin') }}
    union all
    select * from {{ ref('stg_partner_bordereau') }}
),
numbered as (
    select *, row_number() over (partition by policy_id order by source_system, effective_date) as copy_no
    from policies
)
select 'policy' as record_type, policy_id as record_id, source_system, copy_no,
    case
        when copy_no > 1 then 'sent twice'
        when insured_value is null or insured_value <= 0 then 'no insured value'
        when state is null then 'state not recognised'
    end as reason
from numbered
where copy_no > 1 or insured_value is null or insured_value <= 0 or state is null
union all
select 'claim', c.claim_id, 'claims system', 1,
    case
        when p.policy_id is null then 'no matching policy'
        when c.loss_date < p.effective_date or c.loss_date >= p.expiry_date then 'loss date outside the policy term'
        else 'its policy is held'
    end
from {{ ref('stg_claims') }} c
left join numbered p on p.policy_id = c.policy_id and p.copy_no = 1
where p.policy_id is null or c.loss_date < p.effective_date or c.loss_date >= p.expiry_date
    or p.insured_value is null or p.insured_value <= 0 or p.state is null
