select id as order_id, post_id, amount_usd
from {{ source('raw', 'orders') }}
