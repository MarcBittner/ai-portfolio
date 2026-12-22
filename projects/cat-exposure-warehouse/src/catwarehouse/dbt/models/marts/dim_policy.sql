select policy_id, source_system, peril, state, cat_zone, effective_date, expiry_date,
    effective_date <= date '{{ var("as_of") }}' and expiry_date > date '{{ var("as_of") }}' as in_force,
    written_premium, insured_value,
    (written_premium * least(1.0, greatest(0, date_diff('day', effective_date, date '{{ var("as_of") }}'))
        / date_diff('day', effective_date, expiry_date)))::decimal(14, 2) as earned_premium
from {{ ref('int_policies') }}
