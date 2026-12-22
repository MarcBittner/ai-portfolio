with shipped as (
  select r.store_code, r.sku, sum(r.shipped_cases) * 12 as cans_shipped
  from order_recon r where r.store_code is not null group by 1, 2
), sold as (
  select p.store_code, x.sku, sum(p.units) as cans_sold
  from pos p join crosswalk x on x.source = 'pos' and x.code = p.upc
  where p.op <> 'D' group by 1, 2
)
select s.store_code, s.sku, cast(s.cans_shipped as bigint) as cans_shipped,
       cast(o.cans_sold as bigint) as cans_sold
from shipped s join sold o on o.store_code = s.store_code and o.sku = s.sku
order by 1, 2
