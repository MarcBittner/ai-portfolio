select id as campaign_id, brand, name as campaign_name, budget_usd
from {{ source('raw', 'campaigns') }}
