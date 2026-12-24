select c.id as contact_id, count(f.id) * 10 as score
from {{ ref('stg_hubspot__contact') }} c
left join {{ ref('stg_hubspot__form_submission') }} f on f.contact_id = c.id
group by 1
