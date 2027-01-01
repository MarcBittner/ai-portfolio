select
    bill_id,
    status,
    user_id,
    product,
    min(bill_time)::timestamp as bill_time_utc,
    count(*) as reports
from {{ source('raw', 'bills') }}
group by bill_id, status, user_id, product
