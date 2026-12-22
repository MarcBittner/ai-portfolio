-- the program partner sends full state names, cents and its own peril codes
with raw as (
    select * from read_csv('{{ var("feed_dir") }}/partner_bordereau.csv', header = true, all_varchar = true)
)
select
    "CertificateRef"                                as policy_id,
    'program partner'                               as source_system,
    case "Cover" when 'EQ' then 'EARTHQUAKE' when 'HU' then 'HURRICANE'
                 when 'FL' then 'FLOOD' else "Cover" end as peril,
    case "RiskState" when 'California' then 'CA' when 'Washington' then 'WA' when 'Oregon' then 'OR'
                     when 'Florida' then 'FL' when 'Texas' then 'TX' when 'Hawaii' then 'HI' end as state,
    "AccumZone"                                     as cat_zone,
    try_cast("Inception" as date)                   as effective_date,
    try_cast("Inception" as date) + interval 1 year as expiry_date,
    (try_cast("GrossPremiumCents" as bigint) / 100.0)::decimal(14, 2) as written_premium,
    try_cast("TotalInsuredValue" as decimal(16, 2)) as insured_value
from raw
