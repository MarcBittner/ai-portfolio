select trail_id, name, region, distance_mi, gain_ft, high_point_ft, dogs_allowed
from {{ source('bronze', 'trails') }}
