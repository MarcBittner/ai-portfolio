select
    cast(week_start as date) as week_start,
    upper(trim(campaign_id)) as campaign_id,
    channel,
    cast(spend as decimal(12, 2)) as spend,
    cast(clicks as integer) as clicks
from {{ ref('brz_media_delivery') }}
where not quarantined
