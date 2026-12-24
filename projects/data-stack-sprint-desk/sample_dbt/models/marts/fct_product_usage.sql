select s.account_id, date_trunc('day', e.started_at) as day, count(*) as sessions
from {{ ref('stg_product_app__session_event') }} e
join {{ ref('stg_product_app__subscription') }} s on s.account_id = e.account_id
group by 1, 2
