select m.week_start, c.client_name, m.channel, sum(m.spend) as spend, sum(m.clicks) as clicks
from {{ ref('slv_media') }} as m
join {{ ref('slv_campaigns') }} as c on m.campaign_id = c.campaign_id
group by m.week_start, c.client_name, m.channel
