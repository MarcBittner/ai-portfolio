-- A list price more than three times the price paid points to a unit error in the supplier feed.
select o.po_id, o.unit_price, c.list_price
from {{ ref('stg_orders') }} o
join {{ ref('stg_catalog') }} c using (item_id)
where c.list_price > 3 * o.unit_price or c.list_price < o.unit_price
