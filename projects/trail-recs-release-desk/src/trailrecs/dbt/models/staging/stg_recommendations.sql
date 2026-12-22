select week, event_id, member_id, trail_id, hiked, distance as distance_mi
from {{ source('bronze', 'recommendations') }}
