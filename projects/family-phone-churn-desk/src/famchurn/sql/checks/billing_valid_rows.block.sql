-- billing: price is positive and no subscription ends before it starts
select sub_id from raw_billing_subscriptions where price_cents <= 0 or ended_on < started_on
