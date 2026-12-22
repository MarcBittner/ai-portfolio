-- Finance dashboard: every ended billing row / subscriptions open on the 1st.
select (select count(*) from stg_subscriptions where date_trunc('month', ended_on) = $month) as lost,
       count(*) as base
from stg_subscriptions
where started_on < $month and (ended_on is null or ended_on >= $month)
