with invoiced as (
  select e.order_no, coalesce(x.sku, concat('unmapped:', e.item_code)) as sku,
         max(e.store_code) as store_code, max(e.order_date) as order_date, sum(e.cases) as cases
  from erp e left join crosswalk x on x.source = 'erp' and x.code = e.item_code
  where e.op <> 'D' group by 1, 2
), shipped as (
  select w.order_no, coalesce(x.sku, concat('unmapped:', w.wms_code)) as sku, sum(w.cases) as cases
  from wms w left join crosswalk x on x.source = 'wms' and x.code = w.wms_code
  where w.op <> 'D' group by 1, 2
)
select coalesce(i.order_no, s.order_no) as order_no,
       coalesce(i.sku, s.sku) as sku,
       i.store_code, d.region,
       cast(coalesce(i.cases, 0) as bigint) as invoiced_cases,
       cast(coalesce(s.cases, 0) as bigint) as shipped_cases,
       case
         when coalesce(i.sku, s.sku) like 'unmapped:%' then 'unmapped item code'
         when i.cases is null then 'shipped, not invoiced'
         when s.cases is null then 'invoiced, not shipped'
         when s.cases < i.cases then 'short shipped'
         when s.cases > i.cases then 'over shipped'
         else 'matched'
       end as status
from invoiced i
full outer join shipped s on s.order_no = i.order_no and s.sku = i.sku
left join dim_store d on d.store_code = i.store_code
  and i.order_date >= d.valid_from and i.order_date < d.valid_to
order by 1, 2
