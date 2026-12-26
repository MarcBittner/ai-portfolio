-- One row per rent payment that went out, with the household and the county it belongs to.
select
    p.payment_id,
    p.application_id,
    a.household_id,
    c.county_name,
    c.region,
    p.amount,
    p.paid_on
from {{ source('raw_payments') }} as p
join {{ source('raw_applications') }} as a on a.application_id = p.application_id
left join {{ source('raw_counties') }} as c on c.county_code = p.county_code
where a.status = 'APPROVED'
  and a.is_test = false
