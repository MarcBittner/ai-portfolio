select p.payment_id, p.amount as paid, i.amount as invoiced
from {{ ref('stg_payments') }} as p
inner join {{ ref('stg_invoices') }} as i on p.invoice_id = i.invoice_id
where p.amount <> i.amount
