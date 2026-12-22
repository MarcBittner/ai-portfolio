select order_id, zone, order_status, opened_date
from {{ ref('checked_work_orders') }}
where reject_reason is null
