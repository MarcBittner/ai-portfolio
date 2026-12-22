select member_id, region, usual_distance_mi, usual_gain_ft, has_dog, tenure
from {{ source('bronze', 'members') }}
