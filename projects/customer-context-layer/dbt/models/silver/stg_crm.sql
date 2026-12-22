select 'crm:' || crm_id as record_id, first_name, last_name, {{ norm_email('email') }} as email,
       {{ norm_phone('phone') }} as phone, postcode
from {{ ref('crm_contacts') }}
