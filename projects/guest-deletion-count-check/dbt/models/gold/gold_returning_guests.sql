-- Guests who came in a month and had already come to an earlier show.
with visits as (
  select distinct t.guest_no, s.show_day
  from {{ ref('silver_ticket_sales') }} as t
  join {{ source('landing', 'shows') }} as s on s.show_id = t.show_id
  where t.guest_no is not null and t.status <> 'refunded'
)
select strftime(v.show_day, '%Y-%m') as month, count(distinct v.guest_no)::integer as returning_guests
from visits as v
where exists (select 1 from visits as e where e.guest_no = v.guest_no and e.show_day < v.show_day)
group by 1
