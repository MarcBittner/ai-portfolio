select sf_id, count(*) as row_count
from {{ ref('customer360') }}
group by sf_id
having count(*) > 1
