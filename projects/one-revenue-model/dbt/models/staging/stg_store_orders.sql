select order_id, ordered_at::date as order_date, gross_usd - discount_usd as net_of_discount_usd
from {{ source('raw', 'store_orders') }}
where not is_test
