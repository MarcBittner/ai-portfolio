-- The table behind the monthly report to the state housing office.
select
    county_name,
    count(distinct household_id) as households,
    sum(amount) as amount
from {{ ref('fct_payments') }}
where county_name is not null
group by county_name
