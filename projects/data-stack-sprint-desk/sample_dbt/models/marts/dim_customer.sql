select a.id as account_id, a.industry, s.plan, s.started_at
from {{ ref('stg_salesforce__account') }} a
left join {{ ref('stg_product_app__subscription') }} s on s.account_id = a.id
