-- The de-duplication rule is off until an operator turns it on.
select
    v.visit_id,
    v.request_id,
    p.patient_key,
    v.service_line,
    v.mode,
    cast(v.started_at as timestamp) as started_at
from {{ source('raw', 'visits') }} v
left join {{ ref('stg_patients') }} p using (member_id)
qualify
    not exists (select 1 from {{ source('raw', 'rules') }} where rule = 'dedupe_visits')
    or row_number() over (partition by v.member_id, v.started_at order by v.visit_id) = 1
