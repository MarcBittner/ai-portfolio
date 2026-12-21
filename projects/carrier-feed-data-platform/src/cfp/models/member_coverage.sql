select member_id, feed, plan_code, effective_date, coalesce(term_date, '9999-12-31') as term_date
from {{ ref('stg_eligibility') }}
