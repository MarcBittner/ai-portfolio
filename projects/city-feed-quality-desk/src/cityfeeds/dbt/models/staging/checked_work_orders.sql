-- The legacy export writes dates as DD/MM/YYYY text.
with parsed as (
  select *, try_strptime(opened_on, '%d/%m/%Y') as opened_date
  from {{ source('bronze', 'work_orders') }}
)
select *,
  case
    when zone not in (select zone from {{ source('bronze', 'zones') }}) then 'zone not in asset register'
    when opened_date is null then 'date is not DD/MM/YYYY'
    when row_number() over (partition by order_id order by loaded_at desc) > 1 then 'replaced by a newer row'
  end as reject_reason
from parsed
