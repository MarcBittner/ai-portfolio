select
    policy_no                                       as policy_id,
    'policy admin'                                  as source_system,
    upper(peril)                                    as peril,
    case when upper(state) in ('CA', 'WA', 'OR', 'FL', 'TX', 'HI') then upper(state) end as state,
    zone                                            as cat_zone,
    strptime(effective, '%m/%d/%Y')::date           as effective_date,
    strptime(expiry, '%m/%d/%Y')::date              as expiry_date,
    try_cast(annual_premium as decimal(14, 2))      as written_premium,
    try_cast(insured_value as decimal(16, 2))       as insured_value
from read_csv('{{ var("feed_dir") }}/policy_admin.csv', header = true, all_varchar = true)
