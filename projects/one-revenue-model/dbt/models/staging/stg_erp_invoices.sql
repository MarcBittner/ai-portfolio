select invoice_id, retailer, invoice_date, amount_usd, deduction_usd
from {{ source('raw', 'erp_invoices') }}
