select order_id, {{ norm_email('email') }} as email, {{ norm_phone('phone') }} as phone,
       cast(amount as integer) as amount, cast(ordered_on as date) as ordered_on
from {{ ref('orders') }}
