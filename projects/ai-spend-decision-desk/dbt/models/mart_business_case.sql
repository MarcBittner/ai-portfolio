select initiative_id,
       round(sum((benefit_k - cost_k) / discount)) as npv_k,
       round(sum(benefit_k)) as benefit_3y_k,
       round(sum(cost_k)) as cost_3y_k,
       sum((benefit_k - cost_k) / discount) / sum(cost_k / discount) as return_per_dollar
from {{ ref('int_cash_flows') }}
group by initiative_id
