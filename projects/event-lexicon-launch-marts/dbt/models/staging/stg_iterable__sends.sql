select
    member_id,
    campaign,
    cast(sent_at as timestamp) as sent_at,
    clicked
from {{ source('raw', 'iterable_sends') }}
