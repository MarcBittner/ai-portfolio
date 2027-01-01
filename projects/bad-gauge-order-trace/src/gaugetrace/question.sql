-- Which instruments does a gauge that read low put in doubt, and where are they now?
-- Parameters: $gauge, $home_stand, $since, $last_good, $low, $uncertainty (% of reading), $by_stand.
with test_points as (
    select r.test_id, r.serial, r.life, r.stand, r.tested_utc, r.point_pct, m.model, m.limit_pct,
           -- Limits are a share of the range, not of the reading.
           (r.device_value - r.gauge_value) / m.range_max * 100 as error_pct
    from readings r
    join serials s using (serial)
    join models m using (model)
),
tests as (
    select test_id, serial, life, stand, tested_utc, model, limit_pct,
           count(distinct point_pct) as points,
           max(abs(error_pct)) as largest_error,
           -- The gauge read low, so the instrument may be lower than it looked, never higher.
           min(error_pct - ($low + $uncertainty) * point_pct / 100) as worst_case
    from test_points
    group by all
),
with_gauge as (
    -- By gauge and time, never by stand name. From is included, to is not.
    select t.*, g.gauge
    from tests t
    join gauge_log g
      on g.stand = t.stand and t.tested_utc >= g.from_utc and t.tested_utc < g.to_utc
),
measured as (
    -- One row per instrument life: its latest test on the doubted gauge.
    select *
    from with_gauge
    where tested_utc >= $last_good
      and case when $by_stand then stand = $home_stand else gauge = $gauge end
    qualify row_number() over (partition by serial, life order by tested_utc desc, test_id) = 1
),
later_good as (
    select distinct m.serial, m.life
    from measured m
    join with_gauge t
      on t.serial = m.serial and t.life = m.life and t.tested_utc > m.tested_utc
    where t.gauge <> $gauge and t.points = 2 and t.largest_error <= t.limit_pct
),
placed as (
    select l.serial, l.life, s.shipment_id, s.order_no, s.shipped_on, s.delivered_on,
           o.order_no is not null as order_found, o.customer, o.buyer_kind
    from shipment_lines l
    join shipments s using (shipment_id)
    left join orders o on o.order_no = s.order_no
)
select m.serial, m.life, m.model, m.test_id, m.stand, m.gauge, m.tested_utc, m.limit_pct, m.worst_case,
       case
           when m.tested_utc < $since then 'outside_doubt'
           when m.worst_case >= -m.limit_pct then 'cleared_on_paper'
           when g.serial is not null then 'cleared_by_later_test'
           else 'second_test'
       end as category,
       case
           when p.serial is null then 'shelf'
           when p.order_found then 'order'
           else 'no_order'
       end as place,
       p.order_no, p.shipment_id, p.shipped_on, p.delivered_on, p.customer, p.buyer_kind
from measured m
left join later_good g on g.serial = m.serial and g.life = m.life
left join placed p on p.serial = m.serial and p.life = m.life
order by m.serial, m.life
