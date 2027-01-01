-- What a birth cost: the bills dated from the day of the birth to two weeks after it.
-- Births less than 90 days old may still have bills coming in, and are marked.
select
    p.plan,
    p.person_id,
    p.preg_no,
    sum(c.amount) as cost,
    p.end_date <= cast('{{ var("as_of") }}' as date) - 90 as bills_complete
from {{ ref('pregnancies') }} as p
inner join {{ source('raw', 'raw_claims') }} as c
    on p.plan = c.plan and p.person_id = c.person_id and c.service_date between p.end_date and p.end_date + 14
group by p.plan, p.person_id, p.preg_no, p.end_date
order by p.plan, p.person_id, p.preg_no
