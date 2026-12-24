select e.campaign_id, sum(o.amount) as influenced_amount
from {{ ref('fct_email_engagement') }} e
join {{ ref('stg_salesforce__opportunity') }} o on o.contact_id = e.contact_id
group by 1
