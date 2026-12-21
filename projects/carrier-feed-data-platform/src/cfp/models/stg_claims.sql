select claim_id, member_id, service_date, procedure_code,
       cast(billed_amount as real) as billed_amount,
       cast(coalesce(paid_amount, '0') as real) as paid_amount,
       status, feed
from raw_claims
