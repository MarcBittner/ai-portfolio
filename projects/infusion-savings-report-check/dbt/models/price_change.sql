-- Hospital price change seen among members who stayed, per quarter. Fewer than 3 of them: no row.
with prices as (
    select c.rep, m.employer_id, c.medicine, c.member_id, cast(date_trunc('quarter', c.infusion_day) as date) as q,
        sum(c.paid_cents) / sum(c.units) as unit_cents
    from {{ ref('live_claims') }} c
    join {{ source('raw', 'members') }} m using (member_id)
    where c.pos in (19, 22) and m.move_day is null
    group by all
)
select b.rep, b.employer_id, b.medicine, b.q as base_quarter, n.q as quarter,
    avg(n.unit_cents / b.unit_cents) as factor, count(*) as stayers
from prices b
join prices n on n.rep = b.rep and n.member_id = b.member_id and n.medicine = b.medicine and n.q >= b.q
group by all
having count(*) >= 3
