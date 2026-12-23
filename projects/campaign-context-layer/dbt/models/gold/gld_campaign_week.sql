with media as (
    select week_start, campaign_id, sum(spend) as spend, sum(clicks) as clicks
    from {{ ref('slv_media') }}
    group by week_start, campaign_id
),
refs as (
    select week_start, campaign_id, sum(referrals) as referrals
    from {{ ref('slv_referrals') }}
    group by week_start, campaign_id
)
select
    media.week_start,
    media.campaign_id,
    c.client_name,
    c.service_line,
    c.market,
    media.spend,
    media.clicks,
    coalesce(refs.referrals, 0) as referrals
from media
join {{ ref('slv_campaigns') }} as c on media.campaign_id = c.campaign_id
left join refs on media.week_start = refs.week_start and media.campaign_id = refs.campaign_id
