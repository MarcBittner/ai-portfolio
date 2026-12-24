select visit_id
from {{ ref('ml_visit_features') }}
where last_visit_used >= as_of or last_reading_used >= as_of or last_claim_used >= as_of
