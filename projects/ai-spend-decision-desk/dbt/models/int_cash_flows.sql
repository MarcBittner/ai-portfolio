-- year 1 carries the build cost, any readiness fixes and half the benefit
select i.id as initiative_id, y.year,
       case when y.year = 1 then i.build_k + r.fix_cost_k else 0 end + i.run_k as cost_k,
       (i.revenue_k + i.cost_k + i.risk_k) * s.benefit_confidence * case when y.year = 1 then 0.5 else 1 end as benefit_k,
       power(1 + s.discount_rate, y.year - 1) as discount
from {{ ref('initiatives') }} i
join {{ ref('int_readiness') }} r on r.initiative_id = i.id
cross join {{ ref('scenario') }} s
cross join (select unnest([1, 2, 3]) as year) y
