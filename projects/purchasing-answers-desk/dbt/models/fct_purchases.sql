with tickets as (
    select po_id, count(*) as tickets from {{ source('raw', 'tickets') }} group by 1
),
invoices as (
    select po_id, sum(amount) as invoiced_amount from {{ source('raw', 'invoices') }} group by 1
)
select
    o.po_id, o.order_date, a.lab, c.supplier, c.category, c.item,
    round(o.quantity * o.unit_price, 2) as spend,
    round(o.quantity * c.list_price, 2) as list_value,
    date_diff('day', o.order_date, o.approved_date) as approval_days,
    case when i.po_id is null then 0 else 1 end as invoiced,
    case when abs(i.invoiced_amount - o.quantity * o.unit_price) < 0.01 then 1 else 0 end as matched,
    coalesce(t.tickets, 0) as tickets
from {{ ref('stg_orders') }} o
join {{ ref('stg_catalog') }} c using (item_id)
join {{ source('raw', 'accounts') }} a using (lab_id)
left join invoices i using (po_id)
left join tickets t using (po_id)
where o.status = 'approved'
