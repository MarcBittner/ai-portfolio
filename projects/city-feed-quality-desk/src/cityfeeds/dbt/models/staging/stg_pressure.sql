select sensor_id, zone, reading_at, pressure_psi
from {{ ref('checked_pressure') }}
where reject_reason is null
