-- Q3 days still on the brand where a lower-cost equivalent exists, priced at the equivalent.
with per_drug as (
    select equivalence_group, drug_name, brand_generic,
        sum(days_supply) as days, sum(paid_amount) as paid,
        sum(paid_amount) / sum(days_supply) as paid_per_day
    from {{ ref('fct_claim_fills') }}
    where quarter = 'Q3'
    group by 1, 2, 3
)
select
    b.equivalence_group, b.drug_name as brand_drug, a.drug_name as switch_to,
    b.days as brand_days, b.paid_per_day as brand_per_day, a.paid_per_day as switch_per_day,
    b.days * (b.paid_per_day - a.paid_per_day) as quarterly_savings
from per_drug b
join per_drug a on a.equivalence_group = b.equivalence_group and a.brand_generic <> 'brand'
where b.brand_generic = 'brand'
