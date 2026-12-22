select 'pressure' as feed, sensor_id as record_id, zone, reject_reason, loaded_at
from {{ ref('checked_pressure') }} where reject_reason is not null
union all
select 'service_requests', ticket_id, zone, reject_reason, loaded_at
from {{ ref('checked_service_requests') }} where reject_reason is not null
union all
select 'work_orders', order_id, zone, reject_reason, loaded_at
from {{ ref('checked_work_orders') }}
where reject_reason is not null and reject_reason <> 'replaced by a newer row'
