select c.id as contact_id, e.campaign_id, count(*) as events
from {{ ref('stg_hubspot__email_event') }} e
join {{ ref('stg_hubspot__contact') }} c on c.id = e.contact_id
group by 1, 2
