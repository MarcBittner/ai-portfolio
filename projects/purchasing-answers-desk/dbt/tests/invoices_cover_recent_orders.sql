-- At least 90% of orders approved 3 to 10 days ago must have an invoice.
with recent as (
    select o.po_id, i.po_id is not null as invoiced
    from {{ ref('stg_orders') }} o
    left join (select distinct po_id from {{ source('raw', 'invoices') }}) i using (po_id)
    where o.status = 'approved'
      and o.approved_date between (select max(order_date) from {{ ref('stg_orders') }}) - 10
                              and (select max(order_date) from {{ ref('stg_orders') }}) - 3
)
select avg(invoiced::int) as coverage from recent having avg(invoiced::int) < 0.9
