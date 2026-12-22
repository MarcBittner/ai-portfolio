select ticket_id, zone, category, opened_at, caller_name, caller_phone
from {{ ref('checked_service_requests') }}
where reject_reason is null
