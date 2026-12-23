select
    record_id,
    lower(trim(first_name)) as first_name,
    lower(trim(last_name)) as last_name,
    birth_date,
    college,
    enrolled
from {{ source('raw', 'clearinghouse') }}
