-- Change in paid cost, Q2 to Q3, split into price, volume and mix per day of therapy.
-- The three parts add up to the change exactly.
with by_drug as (
    select drug_name, therapeutic_class,
        sum(case when quarter = 'Q2' then paid_amount else 0 end) as cost_q2,
        sum(case when quarter = 'Q3' then paid_amount else 0 end) as cost_q3,
        sum(case when quarter = 'Q2' then days_supply else 0 end) as days_q2,
        sum(case when quarter = 'Q3' then days_supply else 0 end) as days_q3
    from {{ ref('fct_claim_fills') }}
    group by 1, 2
),
totals as (
    select sum(cost_q2) as cost_q2, sum(days_q2) as days_q2, sum(days_q3) as days_q3 from by_drug
)
select
    d.drug_name, d.therapeutic_class, d.cost_q2, d.cost_q3, d.days_q2, d.days_q3,
    d.days_q3 * (d.cost_q3 / nullif(d.days_q3, 0) - d.cost_q2 / nullif(d.days_q2, 0)) as price_effect,
    (t.days_q3 - t.days_q2) * (d.days_q2 / t.days_q2) * (d.cost_q2 / nullif(d.days_q2, 0)) as volume_effect,
    t.days_q3 * (d.days_q3 / t.days_q3 - d.days_q2 / t.days_q2) * (d.cost_q2 / nullif(d.days_q2, 0)) as mix_effect
from by_drug d cross join totals t
