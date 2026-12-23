select
    member_id,
    'tok_' || substr(md5('demo-salt:' || member_id), 1, 12) as member_token,
    member_name,
    cast(birth_date as date) as birth_date,
    case when 2026 - year(cast(birth_date as date)) >= 65 then '65+'
         when 2026 - year(cast(birth_date as date)) >= 40 then '40-64'
         else 'under 40' end as age_band,
    substr(zip, 1, 3) as zip3,
    plan
from {{ source('raw', 'members') }}
