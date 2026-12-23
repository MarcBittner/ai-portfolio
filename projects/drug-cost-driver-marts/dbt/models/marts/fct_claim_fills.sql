-- Each claim joins the price row in effect on its fill date.
select
    c.claim_id, m.member_id, m.member_token, m.member_name, m.birth_date, m.age_band, m.zip3, m.plan,
    c.ndc, p.drug_name, p.therapeutic_class, p.equivalence_group, p.brand_generic,
    cast(c.fill_date as date) as fill_date,
    'Q' || cast(quarter(cast(c.fill_date as date)) as varchar) as quarter,
    cast(c.days_supply as integer) as days_supply,
    cast(c.quantity as double) as quantity,
    cast(c.paid_amount as double) as paid_amount,
    cast(c.quantity as double) * p.unit_price as list_amount
from {{ source('raw', 'claims') }} c
join {{ ref('stg_members') }} m on m.member_id = c.member_id
join {{ ref('stg_drug_prices') }} p
    on p.ndc = c.ndc
   and cast(c.fill_date as date) >= p.effective_date
   and (p.next_effective_date is null or cast(c.fill_date as date) < p.next_effective_date)
