select
  r.week, r.event_id, r.member_id, r.trail_id, r.hiked,
  m.tenure, m.has_dog,
  abs(t.distance_mi - m.usual_distance_mi) as distance_gap_mi,
  abs(t.gain_ft - m.usual_gain_ft) / 1000.0 as gain_gap_kft,
  t.high_point_ft / 1000.0 as high_point_kft,
  greatest(t.high_point_ft - c.snow_line_ft, 0) / 1000.0 as above_snow_kft,
  case when m.has_dog and not t.dogs_allowed then 1 else 0 end as dog_blocked
from {{ ref('stg_recommendations') }} r
join {{ ref('dim_member') }} m using (member_id)
join {{ ref('dim_trail') }} t using (trail_id)
join {{ source('bronze', 'conditions') }} c on c.week = r.week and c.region = t.region
