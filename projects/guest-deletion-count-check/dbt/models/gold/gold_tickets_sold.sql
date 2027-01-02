-- The one agreed definition of tickets sold: paid tickets, without refunded and free ones,
-- counted on the day of the show and not the day of purchase.
select s.show_id, s.show_day, s.hall,
       coalesce(sum(t.tickets) filter (where t.price_type <> 'free' and t.status <> 'refunded'), 0)::integer as tickets_sold
from {{ source('landing', 'shows') }} as s
left join {{ ref('silver_ticket_sales') }} as t on t.show_id = s.show_id
group by s.show_id, s.show_day, s.hall
