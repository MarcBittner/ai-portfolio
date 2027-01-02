-- One row per sale line, with the guest. The Tableau report reads this table.
select t.line_id as row_key, t.show_id, s.show_day, s.hall, t.price_type, t.tickets, t.status,
       t.guest_name, t.guest_email
from {{ ref('silver_ticket_sales') }} as t
join {{ source('landing', 'shows') }} as s on s.show_id = t.show_id
