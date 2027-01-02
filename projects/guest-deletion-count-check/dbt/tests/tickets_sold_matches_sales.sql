-- Returns the failing rows: a total that does not equal the paid, not refunded tickets underneath it.
select g.show_id, g.tickets_sold, sum(t.tickets) as from_sales
from {{ ref('gold_tickets_sold') }} as g
join {{ ref('silver_ticket_sales') }} as t on t.show_id = g.show_id and t.price_type <> 'free' and t.status <> 'refunded'
group by g.show_id, g.tickets_sold
having g.tickets_sold <> sum(t.tickets)
