create table dim_families as
with first_sub as (
  select family, arg_min(plan, started_on) as first_plan, min(started_on) as started_on
  from stg_subscriptions group by 1
), first_calls as (
  select d.family, arg_min(c.answered * 1.0 / c.calls, c.month) as answered_share
  from stg_devices d join raw_product_checkins c using (serial)
  group by 1
)
select s.family, s.started_on, s.first_plan as plan, coalesce(f.channel, 'unknown') as channel,
       case when d.activated_on - s.started_on <= 7 then 'within 7 days' else 'after 7 days' end as activation,
       case when c.answered_share >= 0.2 then 'answers check-ins' else 'rarely answers' end as checkins
from first_sub s
left join stg_families f using (family)
left join stg_devices d using (family)
left join first_calls c using (family);
