select
    version,
    opened_at // 86400 as day,
    phone,
    language,
    source,
    app_age,
    count(*) as users,
    count(*) filter (where started_trial) as trials
from {{ ref('users') }}
group by all
