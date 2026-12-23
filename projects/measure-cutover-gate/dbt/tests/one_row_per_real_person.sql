select m.person_id
from {{ ref('dim_person') }} d
join {{ source('raw', 'members') }} m using (source_id)
group by m.person_id
having count(distinct d.person_id) > 1
