with paid as (
    select
        user_id,
        bill_id,
        bill_time_utc,
        row_number() over (partition by user_id order by bill_time_utc, bill_id) as nth
    from "warehouse"."main"."stg_bills"
    where product = 'membership' and status = 'paid'
),

refunds as (
    select distinct bill_id from "warehouse"."main"."stg_bills" where status = 'refunded'
)

select
    paid.user_id::varchar as user_id,
    paid.bill_id::varchar as bill_id,
    paid.bill_time_utc::timestamp as paid_at_utc,
    cast(timezone('America/Los_Angeles', timezone('UTC', paid.bill_time_utc)) as date) as paid_date_pacific,
    (refunds.bill_id is not null)::boolean as refunded
from paid
left join refunds on refunds.bill_id = paid.bill_id
where paid.nth = 1
