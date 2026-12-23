select order_id, order_date, region, channel, plant, product_line, gross, discount, cancelled
from {{ source('raw', 'orders') }}
