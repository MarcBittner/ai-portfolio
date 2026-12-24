select id, status, priority, opened_at
from {{ ref('stg_zendesk__ticket') }}
where status <> 'closed'
