select id as post_id, campaign_id, creator_id, impressions, engagements
from {{ source('raw', 'posts') }}
