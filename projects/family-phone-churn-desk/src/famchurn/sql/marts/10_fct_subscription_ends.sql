-- The one place that decides what an ended subscription means.
create table fct_subscription_ends as
select s.sub_id, s.family, s.plan, s.ended_on, date_trunc('month', s.ended_on)::date as month, s.end_reason,
       case
         when s.end_reason = 'pause' then 'paused'
         when s.end_reason = 'plan_change' then 'changed plan'
         when exists (select 1 from stg_subscriptions n
                      where n.family = s.family and n.sub_id <> s.sub_id
                        and n.started_on between s.ended_on and s.ended_on + 14) then 'came back within 14 days'
         else 'churned'
       end as outcome
from stg_subscriptions s
where s.ended_on is not null;
