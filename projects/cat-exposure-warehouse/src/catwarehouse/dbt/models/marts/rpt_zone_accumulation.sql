with zone_value as (
    select cat_zone, peril, count(*) as policies, sum(insured_value) as insured_value
    from {{ ref('dim_policy') }} where in_force group by cat_zone, peril
),
modelled as (
    select v.*, t.damage_ratio, (v.insured_value * t.damage_ratio)::decimal(16, 2) as gross_loss,
        t.retention, t.treaty_limit
    from zone_value v join {{ ref('cat_treaty') }} t using (peril)
)
select cat_zone, peril, policies, insured_value, gross_loss,
    least(gross_loss, retention) + greatest(gross_loss - retention - treaty_limit, 0) as net_retained,
    least(greatest(gross_loss - retention, 0), treaty_limit) as ceded_to_reinsurers,
    gross_loss > retention + treaty_limit as above_treaty_limit
from modelled
order by gross_loss desc
