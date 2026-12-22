select *,
  case
    when zone not in (select zone from {{ source('bronze', 'zones') }}) then 'zone not in asset register'
    when row_number() over (partition by ticket_id order by loaded_at) > 1 then 'duplicate ticket'
  end as reject_reason
from {{ source('bronze', 'service_requests') }}
