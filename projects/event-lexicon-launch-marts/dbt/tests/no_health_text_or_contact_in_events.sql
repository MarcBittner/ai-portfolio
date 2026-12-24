select insert_id, event_name
from {{ ref('stg_mixpanel__events') }}
where list_has_any(property_names, ['support_reason', 'diagnosis', 'concern', 'email', 'full_name', 'phone'])
