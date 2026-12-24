select count(*) as visits, max(m.previous_visits) as previous_visits
from {{ ref('stg_visits') }} v cross join {{ source('raw', 'batch_meta') }} m
having count(*) < 0.8 * max(m.previous_visits)
