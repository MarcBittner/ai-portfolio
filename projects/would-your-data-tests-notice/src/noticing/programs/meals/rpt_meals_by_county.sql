-- Meals served and money to pay back, per county, for the agency's weekly call.
select
    county_name,
    sum(meals) as meals,
    sum(amount) as amount
from {{ ref('fct_meals') }}
group by county_name
