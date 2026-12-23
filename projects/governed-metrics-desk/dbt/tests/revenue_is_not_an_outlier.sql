-- Anomaly: yesterday's net revenue must be within 30% of the same weekday in the four weeks before.
with days as (
    select order_date, sum(net) as net from {{ ref('fct_orders') }} group by 1
),
yesterday as (select max(order_date) as d from days),
usual as (
    select avg(net) as net from days, yesterday where d - order_date in (7, 14, 21, 28)
)
select days.order_date, days.net, usual.net as usual
from days, yesterday, usual
where days.order_date = d and abs(days.net / usual.net - 1) > 0.3
