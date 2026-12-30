-- Accepted quantity per purchase order line: received less rejected at inspection.
select po_number, line, sum(qty_received - qty_rejected) as qty_accepted, sum(qty_rejected) as qty_rejected
from {{ ref('stg_receipts') }}
group by po_number, line
