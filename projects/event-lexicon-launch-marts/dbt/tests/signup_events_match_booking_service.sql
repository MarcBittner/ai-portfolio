select b.booking_id
from {{ ref('stg_bookings__seats') }} as b
left join {{ ref('stg_mixpanel__events') }} as e
    on e.booking_id = b.booking_id and e.event_name = 'group_session_signed_up'
where e.booking_id is null
