select c.claim_id, c.member_id, c.service_date, c.procedure_code, c.billed_amount, c.paid_amount, c.status,
       m.plan_code,
       case when m.member_id is null then 'no_member'
            when c.service_date < m.effective_date or c.service_date > m.term_date then 'outside_coverage'
            else 'covered' end as coverage_check
from {{ ref('stg_claims') }} c
left join {{ ref('member_coverage') }} m on m.member_id = c.member_id
