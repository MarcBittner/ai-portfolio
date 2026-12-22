with post_revenue as (
    select post_id, sum(amount_usd) as revenue_usd
    from {{ ref('stg_orders') }}
    group by post_id
)
select
    k.creator_id,
    k.handle,
    k.tier,
    k.email,
    k.payout_usd,
    count(p.post_id) as posts,
    coalesce(sum(p.impressions), 0)::bigint as impressions,
    round(coalesce(sum(r.revenue_usd), 0), 2) as revenue_usd
from {{ ref('stg_creators') }} as k
left join {{ ref('stg_posts') }} as p on p.creator_id = k.creator_id
left join post_revenue as r on r.post_id = p.post_id
group by k.creator_id, k.handle, k.tier, k.email, k.payout_usd
order by k.creator_id
