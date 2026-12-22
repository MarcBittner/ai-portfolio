select 1
where abs(
    (select coalesce(sum(revenue_usd), 0) from {{ ref('campaign_performance') }})
    - (select coalesce(sum(amount_usd), 0) from {{ ref('stg_orders') }})
) > 0.5
