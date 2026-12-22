with latest as (
  select * from {{ ref('stg_pressure') }}
  qualify row_number() over (partition by sensor_id order by reading_at desc) = 1
),
pressure as (
  select zone,
    round(avg(pressure_psi), 1) as avg_pressure_psi,
    count(*) filter (where pressure_psi < 40) as low_sensors,
    max(reading_at) as pressure_as_of
  from latest group by zone
),
calls as (
  select zone, count(*) as leak_calls from {{ ref('stg_service_requests') }}
  where category = 'Leak or burst' group by zone
),
crews as (
  select zone, count(*) as open_orders from {{ ref('stg_work_orders') }}
  where order_status = 'OPEN' group by zone
)
select z.zone, p.avg_pressure_psi, p.low_sensors, p.pressure_as_of,
  coalesce(c.leak_calls, 0) as leak_calls,
  coalesce(w.open_orders, 0) as open_orders,
  case
    when p.low_sensors >= 2 and coalesce(w.open_orders, 0) = 0 then 'Send a crew'
    when p.low_sensors >= 2 then 'Crew assigned'
    when p.low_sensors = 1 or coalesce(c.leak_calls, 0) >= 2 then 'Watch'
    else 'Normal'
  end as action
from {{ source('bronze', 'zones') }} z
left join pressure p using (zone)
left join calls c using (zone)
left join crews w using (zone)
