-- The member's own hospital price per unit in the last quarter billed before the move.
with pre as (
    select c.rep, c.member_id, c.infusion_day, c.units, c.paid_cents, date_trunc('quarter', c.infusion_day) as q
    from {{ ref('live_claims') }} c
    join {{ source('raw', 'members') }} m using (member_id)
    where c.pos in (19, 22) and c.infusion_day < m.move_day
),
last_q as (select rep, member_id, max(q) as q, arg_max(units, infusion_day) as usual_units from pre group by all)
select p.rep, p.member_id, sum(p.paid_cents) / sum(p.units) as base_cents, cast(l.q as date) as base_quarter, l.usual_units
from pre p join last_q l on p.rep = l.rep and p.member_id = l.member_id and p.q = l.q
group by p.rep, p.member_id, l.q, l.usual_units
