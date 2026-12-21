select member_id, first_name, last_name, birth_date, effective_date, term_date, plan_code, feed
from (
  select *, row_number() over (partition by feed, member_id order by effective_date desc) as rn
  from raw_eligibility
)
where rn = 1
