-- Saving: the same units at the member's own hospital price, carried forward, less what was paid.
with x as (
    select a.*, b.base_cents, b.base_quarter, b.usual_units,
        coalesce(p.factor, 1.0) as factor, b.base_cents is null as no_price, p.factor is null as no_price_change, p.stayers,
        case when a.n_cheap > 0 then a.units_cheap else coalesce(b.usual_units, 0) end as units
    from {{ ref('infusion_answered') }} a
    left join {{ ref('member_base') }} b on b.rep = a.rep and b.member_id = a.member_id
    left join {{ ref('price_change') }} p
        on p.rep = a.rep and p.employer_id = a.employer_id and p.medicine = a.medicine
        and p.base_quarter = b.base_quarter and p.quarter = cast(date_trunc('quarter', a.due_day) as date)
),
y as (
    -- Without a hospital price from before the move there is nothing to compare with yet, so nothing is counted.
    select * replace (case when status = 'saved' and no_price then 'open' else status end as status),
        cast(coalesce(round(units * base_cents * factor), 0) as bigint) as expected_cents
    from x
)
select *,
    cast(case when status = 'saved' then expected_cents - paid_cheap_cents
              when n_hosp > 0 and n_cheap > 0 then -paid_cheap_cents
              else 0 end as bigint) as saving_cents
from y
