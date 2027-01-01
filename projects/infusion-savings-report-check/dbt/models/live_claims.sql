-- Claims as the plan knew them on each report day: newest version of each claim, reversals gone, doubled bills once.
with newest as (
    select a.rep, c.*,
        row_number() over (partition by a.rep, c.claim_id order by c.version desc, c.received_day desc) as rn
    from {{ source('raw', 'claims') }} c
    join {{ source('raw', 'as_of') }} a on c.received_day <= a.day
)
select rep, claim_id, member_id, medicine, infusion_day, received_day, pos, units, paid_cents, kind = 'replacement' as resent
from newest
where rn = 1 and kind <> 'reversal'
qualify row_number() over (partition by rep, member_id, medicine, infusion_day, pos, units, paid_cents order by claim_id) = 1
