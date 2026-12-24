-- The same patient cannot start two visits at the same minute.
select patient_key, started_at, count(*) as copies
from {{ ref('stg_visits') }}
group by 1, 2
having count(*) > 1
