select
    id as payment_id,
    invoice_id,
    lower(split_part(customer_email, '@', 2)) as email_domain,
    amount,
    status,
    paid_on
from {{ source('raw', 'stripe_payments') }}
