-- Nested JSON from the web tracker, flattened once here.
select event_id,
       json_extract_string(payload, '$.device.id') as device_id,
       {{ norm_email("json_extract_string(payload, '$.user.email')") }} as email,
       json_extract_string(payload, '$.event.type') as event_type,
       nullif(json_extract_string(payload, '$.event.item.name'), '') as item,
       cast(json_extract_string(payload, '$.ts') as date) as happened_on
from {{ ref('web_events') }}
