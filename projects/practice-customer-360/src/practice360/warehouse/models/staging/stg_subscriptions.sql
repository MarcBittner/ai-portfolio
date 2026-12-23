select
    id as subscription_id,
    nullif(sf_id, '') as sf_id,
    trim(name) as name,
    lower(split_part(billing_email, '@', 2)) as email_domain,
    zip,
    mrr,
    status
from {{ source('raw', 'maxio_subscriptions') }}
