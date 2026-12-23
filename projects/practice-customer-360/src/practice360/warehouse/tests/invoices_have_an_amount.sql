select invoice_id, name
from {{ ref('stg_invoices') }}
where amount is null
