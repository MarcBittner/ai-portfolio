-- One row per invoice line: purchase order, receipt and invoice side by side, with the first rule it fails.
with billed as (
    select *,
        sum(qty_billed) over (partition by po_number, line order by invoice_no) as qty_billed_to_date
    from {{ ref('stg_invoice_lines') }}
)
select
    b.row_id, b.invoice_no, b.vendor, b.po_ref, b.po_number, b.line,
    p.part, p.qty_ordered, p.unit_price_cents as po_price_cents,
    coalesce(r.qty_accepted, 0) as qty_accepted, coalesce(r.qty_rejected, 0) as qty_rejected,
    b.qty_billed, b.unit_price_cents as billed_price_cents, b.qty_billed_to_date,
    b.qty_billed * b.unit_price_cents as amount_cents,
    case
        when p.po_number is null then 'no_po'
        when b.vendor <> p.supplier then 'wrong_vendor'
        when b.qty_billed_to_date > p.qty_ordered then 'billed_over_order'
        when coalesce(r.qty_accepted, 0) = 0 then 'not_received'
        when b.qty_billed_to_date > r.qty_accepted then 'billed_over_received'
        when (b.unit_price_cents - p.unit_price_cents) * 1000 > p.unit_price_cents * {{ var('tolerance_permille') }}
            then 'price_over'
        else 'matched'
    end as status
from billed b
left join {{ source('raw_po_lines') }} p on p.po_number = b.po_number and p.line = b.line
left join {{ ref('int_received') }} r on r.po_number = b.po_number and r.line = b.line
