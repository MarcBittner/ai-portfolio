with premium as (
    select peril, count(*) filter (where in_force) as policies_in_force,
        sum(written_premium) as written_premium, sum(earned_premium) as earned_premium
    from {{ ref('dim_policy') }} group by peril
),
losses as (select peril, sum(incurred) as incurred from {{ ref('fct_claim') }} group by peril)
select p.*, coalesce(l.incurred, 0) as incurred,
    round(100 * coalesce(l.incurred, 0) / nullif(p.earned_premium, 0), 1) as loss_ratio_pct
from premium p left join losses l using (peril)
order by p.written_premium desc
