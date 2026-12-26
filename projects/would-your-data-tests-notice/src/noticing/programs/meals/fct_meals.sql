-- One row per claim from a meal site, priced at the rate for its kind of meal.
select
    m.claim_id,
    m.site_id,
    s.county_name,
    m.meal_type,
    m.meals,
    m.meals * r.rate as amount,
    m.served_on
from {{ source('raw_claims') }} as m
join {{ source('raw_sites') }} as s on s.site_id = m.site_id
left join {{ source('raw_rates') }} as r on r.meal_type = m.meal_type
where m.voided = false
