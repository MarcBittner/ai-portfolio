-- The newest completed visit must be from the night being loaded.
select max(v.visit_date) as newest_visit, max(m.batch_date) as batch_date
from {{ ref('stg_visits') }} v cross join {{ source('raw', 'batch_meta') }} m
where v.status = 'completed'
having max(v.visit_date) < max(m.batch_date)
