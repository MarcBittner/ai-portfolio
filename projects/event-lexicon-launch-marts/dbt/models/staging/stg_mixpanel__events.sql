select
    insert_id,
    event_name,
    member_id,
    cast(sent_at as timestamp) as sent_at,
    json_extract_string(properties, '$.session_id') as session_id,
    json_extract_string(properties, '$.booking_id') as booking_id,
    json_extract_string(properties, '$.platform') as platform,
    json_keys(properties) as property_names
from {{ source('raw', 'mixpanel_events') }}
qualify row_number() over (partition by insert_id order by sent_at) = 1
