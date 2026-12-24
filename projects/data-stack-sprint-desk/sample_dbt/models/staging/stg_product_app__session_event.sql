select * from {{ source('product_app', 'session_event') }}
