-- One row per family per month it was a customer on the 1st (a paused family is still a customer).
create table fct_family_months as
with months as (
  select unnest(generate_series(date '2026-05-01', date '2026-11-01', interval 1 month))::date as month
), churn as (
  select family, month, ended_on from fct_subscription_ends where outcome = 'churned'
), first_sub as (
  select family, min(started_on) as started_on from stg_subscriptions group by 1
)
select m.month, f.family,
       c.family is not null as churned
from months m
join first_sub f on f.started_on < m.month
left join churn c on c.family = f.family and c.month = m.month
where not exists (select 1 from churn p where p.family = f.family and p.ended_on < m.month);
