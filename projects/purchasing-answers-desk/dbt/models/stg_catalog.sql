select c.item_id, c.item, c.category, s.supplier, c.list_price
from {{ source('raw', 'catalog') }} c
join {{ source('raw', 'suppliers') }} s using (supplier_id)
