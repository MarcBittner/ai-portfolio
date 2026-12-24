select r.month, sum(r.amount) as revenue, count(distinct c.account_id) as customers
from {{ ref('fct_revenue') }} r
cross join {{ ref('dim_customer') }} c
group by 1
