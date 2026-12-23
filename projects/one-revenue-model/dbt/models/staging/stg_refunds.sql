select refund_id, channel, refund_date, amount_usd
from {{ source('raw', 'refunds') }}
