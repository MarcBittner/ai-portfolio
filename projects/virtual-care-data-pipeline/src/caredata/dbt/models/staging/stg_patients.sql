select
    md5('demo-salt:' || member_id) as patient_key,
    member_id,
    market,
    case
        when date_diff('year', cast(birth_date as date), date '2026-12-01') < 18 then '0-17'
        when date_diff('year', cast(birth_date as date), date '2026-12-01') < 45 then '18-44'
        when date_diff('year', cast(birth_date as date), date '2026-12-01') < 65 then '45-64'
        else '65+'
    end as age_band
from {{ source('raw', 'patients') }}
