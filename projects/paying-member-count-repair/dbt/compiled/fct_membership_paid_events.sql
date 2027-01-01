-- What the server sends once the repair is made at the source: one message for each first paid bill.
select
    'Membership Paid' as event_type,
    user_id,
    'billing-server' as device_id,
    epoch_ms(paid_at_utc) as time,
    'bill-' || bill_id as insert_id,
    json_object('bill_id', bill_id) as event_properties
from "warehouse"."main"."fct_first_paid_bills"
