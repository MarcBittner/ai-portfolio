select t.id as ticket_id, t.subject, e.body as answer
from {{ ref('stg_zendesk__ticket') }} t
join {{ ref('stg_zendesk__ticket_event') }} e on e.ticket_id = t.id
