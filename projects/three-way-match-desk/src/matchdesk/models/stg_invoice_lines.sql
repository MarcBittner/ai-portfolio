-- Suppliers type the PO number by hand. Rebuild it from its digits.
select
    row_number() over (order by invoice_no, line) as row_id,
    invoice_no,
    vendor,
    po_ref,
    case when {{ var('normalise') }} = 1
        then 'PO-' || replace(replace(replace(replace(upper(po_ref), 'PO', ''), '#', ''), '-', ''), ' ', '')
        else po_ref
    end as po_number,
    line,
    qty_billed,
    unit_price_cents
from {{ source('raw_invoice_lines') }}
