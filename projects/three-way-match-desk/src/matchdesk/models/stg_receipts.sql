-- One row per receipt. A retried sync repeats rows; keep the first copy.
with ranked as (
    select *, row_number() over (partition by receipt_id order by sync_batch) as copy_no
    from {{ source('raw_receipts') }}
)
select receipt_id, po_number, line, qty_received, qty_rejected, received_on
from ranked
where copy_no = 1 or {{ var('dedupe') }} = 0
