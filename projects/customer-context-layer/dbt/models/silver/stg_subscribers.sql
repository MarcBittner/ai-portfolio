select 'esp:' || subscriber_id as record_id, first_name, last_name, {{ norm_email('email') }} as email,
       postcode, email_consent, updated_on as consent_on
from {{ ref('email_subscribers') }}
