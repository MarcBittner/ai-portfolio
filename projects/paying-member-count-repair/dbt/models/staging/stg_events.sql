with parsed as (
    select
        event_type,
        user_id,
        device_id,
        make_timestamp(time * 1000) as event_time_utc,
        make_timestamp(server_upload_time * 1000) as received_at_utc,
        insert_id,
        json_extract_string(event_properties, '$.checkout_version') as checkout_version,
        json_extract_string(event_properties, '$.sent_from') as sent_from,
        json_extract_string(event_properties, '$.page_path') as page_path,
        json_extract_string(event_properties, '$.document_name') as document_name
    from {{ source('raw', 'events') }}
)

select
    event_type,
    user_id,
    device_id,
    event_time_utc,
    received_at_utc,
    insert_id,
    checkout_version,
    sent_from,
    {% if var('replace_page_topics') -%}
    case
        when page_path is null then null
        when page_path like '%/documents/%' then 'document page'
        when page_path like '%/checkout%' then 'checkout page'
        else 'other page'
    end as page_type,
    {%- else -%}
    page_path as page_type,
    {%- endif %}
    -- restricted: the only place a case topic survives, and no model for analysts selects it
    nullif(regexp_extract(coalesce(page_path, ''), '/documents/([a-z-]+)', 1), '') as matter_topic
from parsed
