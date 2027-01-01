-- Which bills answer each due infusion: none, one place, two places.
with bills as (
    select d.rep, d.member_id, d.due_day,
        count(*) filter (where c.pos in (11, 12)) as n_cheap,
        count(*) filter (where c.pos in (19, 22)) as n_hosp,
        coalesce(sum(c.units) filter (where c.pos in (11, 12)), 0) as units_cheap,
        coalesce(sum(c.paid_cents) filter (where c.pos in (11, 12)), 0) as paid_cheap_cents,
        coalesce(sum(c.paid_cents) filter (where c.pos in (19, 22)), 0) as paid_hosp_cents,
        max(c.received_day) filter (where c.pos in (11, 12)) as cheap_received,
        max(c.received_day) filter (where c.pos in (19, 22)) as hosp_received,
        max(c.pos) filter (where c.pos in (11, 12)) as pos_cheap,
        bool_or(c.resent) as resent
    from {{ ref('infusion_due') }} d
    join {{ ref('live_claims') }} c
        on c.rep = d.rep and c.member_id = d.member_id and c.medicine = d.medicine
        and date_diff('day', d.due_day, c.infusion_day) > -(d.rhythm_days // 2)
        and date_diff('day', d.due_day, c.infusion_day) <= d.rhythm_days // 2
    group by all
),
notes as (
    select d.rep, d.member_id, d.due_day,
        bool_or(n.note = 'missed') as known_missed, bool_or(n.note = 'reaction') as reaction
    from {{ ref('infusion_due') }} d
    join {{ source('raw', 'care_notes') }} n
        on n.member_id = d.member_id and n.noted_day <= d.day
        and date_diff('day', d.due_day, n.infusion_day) > -(d.rhythm_days // 2)
        and date_diff('day', d.due_day, n.infusion_day) <= d.rhythm_days // 2
    group by all
)
select d.rep, d.day, d.member_id, d.employer_id, d.medicine, d.due_day, d.rhythm_days,
    coalesce(b.n_cheap, 0) as n_cheap, coalesce(b.n_hosp, 0) as n_hosp, coalesce(b.units_cheap, 0) as units_cheap,
    coalesce(b.paid_cheap_cents, 0) as paid_cheap_cents, coalesce(b.paid_hosp_cents, 0) as paid_hosp_cents,
    b.cheap_received, b.hosp_received, b.pos_cheap, coalesce(b.resent, false) as resent,
    coalesce(n.known_missed, false) as known_missed, coalesce(n.reaction, false) as reaction,
    case when coalesce(b.n_hosp, 0) > 0 then 'not_saving'
         when coalesce(b.n_cheap, 0) > 0 then 'saved'
         when coalesce(n.known_missed, false) then 'not_saving'
         else 'open' end as status
from {{ ref('infusion_due') }} d
left join bills b using (rep, member_id, due_day)
left join notes n using (rep, member_id, due_day)
