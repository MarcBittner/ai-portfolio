-- Shared outside the company: groups under 11 members are suppressed.
select
    plan, therapeutic_class,
    case when count(distinct member_token) < 11 then null else count(distinct member_token) end as members,
    case when count(distinct member_token) < 11 then null else round(sum(paid_amount), 2) end as paid_amount,
    count(distinct member_token) < 11 as suppressed
from {{ ref('fct_claim_fills') }}
where quarter = 'Q3'
group by 1, 2
