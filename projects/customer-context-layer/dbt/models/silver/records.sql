select record_id, 'crm' as source, first_name, last_name, email, phone, postcode,
       cast(null as boolean) as email_consent, cast(null as date) as consent_on
from {{ ref('stg_crm') }}
union all
select record_id, 'esp', first_name, last_name, email, null, postcode, email_consent, cast(consent_on as date)
from {{ ref('stg_subscribers') }}
union all
select 'order:' || order_id, 'order', null, null, email, phone, null, null, null
from {{ ref('stg_orders') }}
union all
select 'web:' || device_id, 'web', null, null, email, null, null, null, null
from {{ ref('devices') }}
