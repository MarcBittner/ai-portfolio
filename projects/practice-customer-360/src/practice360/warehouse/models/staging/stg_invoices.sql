select
    id as invoice_id,
    trim(customer_name) as name,
    zip,
    amount,
    due_on,
    status
from {{ source('raw', 'netsuite_invoices') }}
