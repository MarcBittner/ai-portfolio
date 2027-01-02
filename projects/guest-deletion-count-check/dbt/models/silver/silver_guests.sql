select guest_no, max(guest_name) as guest_name, max(guest_email) as guest_email, max(phone) as phone,
       count(distinct order_no) as orders
from {{ ref('silver_ticket_sales') }}
where guest_no is not null
group by guest_no
