-- billing: each subscription id appears once
select sub_id from raw_billing_subscriptions group by 1 having count(*) > 1
