-- The nightly copy of the ticket shop's file. It only appends: a line copied once stays until someone removes it.
select line_id, order_no, guest_no, name, email, phone, show_id, seat, price_type, tickets, bought_at, status
from {{ source('landing', 'ticket_shop_file') }}
{% if is_incremental() %}
where line_id not in (select line_id from {{ this }})
{% endif %}
