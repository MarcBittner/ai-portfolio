select
    member_id,
    employer
from {{ source('raw', 'members') }}
