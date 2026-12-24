select
    advocate_id,
    patient_id,
    count(*) filter (where status = 'completed') as visits_completed,
    count(*) filter (where status = 'scheduled') as visits_scheduled,
    max(visit_date) as last_visit_date
from {{ ref('fct_visit') }}
group by advocate_id, patient_id
