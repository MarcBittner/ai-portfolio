select date_trunc('month', t.posted_at) as month, g.name as account, sum(t.amount) as amount
from {{ ref('stg_netsuite__transaction_line') }} t
join {{ ref('stg_netsuite__gl_account') }} g on g.id = t.gl_account_id
group by 1, 2
