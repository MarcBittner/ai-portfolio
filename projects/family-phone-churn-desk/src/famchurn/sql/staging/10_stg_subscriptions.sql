create table stg_subscriptions as
select sub_id, lower(trim(email)) as family, plan, started_on, ended_on, end_reason, price_cents
from raw_billing_subscriptions;
