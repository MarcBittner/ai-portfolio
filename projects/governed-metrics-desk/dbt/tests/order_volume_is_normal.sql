-- Volume: yesterday must hold at least 70% of the median day of the four weeks before.
with days as (
    select order_date, count(*) as n from {{ ref('stg_orders') }} group by 1
),
yesterday as (select max(order_date) as d from days),
usual as (select median(n) as n from days, yesterday where order_date between d - 28 and d - 1)
select days.order_date, days.n, usual.n as usual
from days, yesterday, usual
where days.order_date = d and days.n < 0.7 * usual.n
