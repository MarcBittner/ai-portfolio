select s.subscription_id, s.name, s.mrr * 12 as arr
from {{ ref('stg_subscriptions') }} as s
inner join {{ ref('int_identity_map') }} as m on m.source = 'Maxio' and m.source_key = s.subscription_id
where s.status = 'active' and m.sf_id is null
