-- Monthly family churn: families lost in the month / families who were customers on the 1st.
-- A pause, a plan change, or a return within 14 days is not churn.
select count(*) filter (where churned) as lost, count(*) as base
from fct_family_months
where month = $month
