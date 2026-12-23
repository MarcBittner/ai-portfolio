select
    order_date, region, channel, plant, product_line,
    count(*) filter (where not cancelled) as orders,
    sum(gross) as gross,
    sum(case when cancelled then gross - discount else 0 end) as cancelled_value,
    sum(case when cancelled then 0 else discount end) as discounts,
    sum(refund) as refunds,
    sum(net) as net,
    sum(returned) filter (where not cancelled) as returned_orders,
    sum(shipped) filter (where not cancelled) as shipped_orders,
    sum(on_time) filter (where not cancelled) as on_time_orders
from {{ ref('fct_orders') }}
group by all
