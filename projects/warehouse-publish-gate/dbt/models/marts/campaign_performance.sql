with post_revenue as (
    select post_id, count(*) as orders, sum(amount_usd) as revenue_usd
    from {{ ref('stg_orders') }}
    group by post_id
)
select
    c.campaign_id,
    c.brand,
    c.campaign_name,
    count(distinct p.creator_id) as creators,
    sum(p.impressions) as impressions,
    round(sum(p.engagements) * 100.0 / nullif(sum(p.impressions), 0), 2) as engagement_pct,
    coalesce(sum(r.orders), 0)::bigint as orders,
    round(coalesce(sum(r.revenue_usd), 0), 2) as revenue_usd,
    round(coalesce(sum(r.revenue_usd), 0) / nullif(c.budget_usd, 0), 2) as revenue_per_budget_dollar
from {{ ref('stg_campaigns') }} as c
left join {{ ref('stg_posts') }} as p on p.campaign_id = c.campaign_id
left join post_revenue as r on r.post_id = p.post_id
group by c.campaign_id, c.brand, c.campaign_name, c.budget_usd
order by c.campaign_id
