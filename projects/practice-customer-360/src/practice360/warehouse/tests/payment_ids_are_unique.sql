select payment_id, count(*) as row_count
from {{ ref('stg_payments') }}
group by payment_id
having count(*) > 1
