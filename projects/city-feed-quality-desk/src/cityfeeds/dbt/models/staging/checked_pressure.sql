select *,
  case
    when zone not in (select zone from {{ source('bronze', 'zones') }}) then 'zone not in asset register'
    when pressure_psi is null or pressure_psi < 0 or pressure_psi > 200 then 'pressure outside 0 to 200 psi'
    when row_number() over (partition by sensor_id, reading_at order by loaded_at) > 1 then 'duplicate reading'
  end as reject_reason
from {{ source('bronze', 'pressure_readings') }}
