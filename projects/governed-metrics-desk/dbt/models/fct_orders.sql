select
    o.*,
    case when o.cancelled then 0 else coalesce(r.refund, 0) end as refund,
    case when o.cancelled then 0 else o.gross - o.discount - coalesce(r.refund, 0) end as net,
    case when r.order_id is null then 0 else 1 end as returned,
    case when s.order_id is null then 0 else 1 end as shipped,
    case when s.shipped_date <= o.order_date + 2 then 1 else 0 end as on_time
from {{ ref('stg_orders') }} o
left join {{ source('raw', 'returns') }} r using (order_id)
left join {{ source('raw', 'shipments') }} s using (order_id)
