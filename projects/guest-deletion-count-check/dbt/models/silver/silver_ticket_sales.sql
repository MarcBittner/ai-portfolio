-- Cleaned sales: the bronze copy plus the sales that were kept after their tie to a guest was cut.
select line_id, order_no, guest_no, name as guest_name, lower(trim(email)) as guest_email, phone,
       show_id, seat, price_type, tickets, status
from {{ ref('bronze_ticket_lines') }}
union all
select 'kept-' || row_number() over (order by show_id, price_type, tickets, bought_period),
       null, null, null, null, null, show_id, null, price_type, tickets, 'ok'
from {{ source('privacy', 'untied_sales') }}
