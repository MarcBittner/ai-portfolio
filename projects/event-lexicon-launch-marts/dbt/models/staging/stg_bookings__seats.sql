select
    booking_id,
    member_id,
    session_id,
    cast(booked_at as timestamp) as booked_at
from {{ source('raw', 'bookings') }}
