select id as creator_id, handle, email, tier, payout_usd
from {{ source('raw', 'creators') }}
