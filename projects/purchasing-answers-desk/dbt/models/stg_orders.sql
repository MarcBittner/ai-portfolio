select po_id, order_date, approved_date, lab_id, item_id, quantity, unit_price, status
from {{ source('raw', 'orders') }}
