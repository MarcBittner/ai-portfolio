select strftime(revenue_date, '%Y-%m') as month, channel, sum(net_revenue_usd) as net_revenue_usd
from {{ ref('fct_revenue') }}
group by 1, 2
