select
    sf_id,
    name,
    crm_arr,
    arr as billing_arr,
    crm_arr - arr as difference,
    case
        when arr = 0 and cancelled_subscriptions > 0 then 'Cancelled in billing, still open in the CRM'
        when arr = 0 then 'No subscription matched to this practice yet'
        when crm_arr < arr then 'Upgraded in billing, CRM amount not updated'
        else 'CRM amount is higher than what is billed'
    end as likely_reason
from {{ ref('customer360') }}
where crm_arr <> arr
