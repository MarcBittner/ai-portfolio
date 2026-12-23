select order_id, ordered_at::date as order_date, gross_usd
from {{ source('raw', 'market_orders') }}
