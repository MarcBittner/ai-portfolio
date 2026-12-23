-- Columns are listed by name so a patient field sent by a vendor cannot pass this layer.
select
    referral_id,
    cast(week_start as date) as week_start,
    upper(trim(campaign_id)) as campaign_id,
    cast(referrals as integer) as referrals
from {{ ref('brz_referrals') }}
where not quarantined
