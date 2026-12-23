with unlocked as (
    select i.depends_on as id, sum(b.npv_k) as npv_k
    from {{ ref('initiatives') }} i
    join {{ ref('mart_business_case') }} b on b.initiative_id = i.id
    join {{ ref('int_readiness') }} r on r.initiative_id = i.id
    where i.depends_on is not null and b.npv_k > 0 and r.gates_failed = 0
    group by i.depends_on
),
base as (
    select i.*, r.readiness, r.gates_failed, r.failed_gates, r.fix_cost_k,
           b.npv_k, b.benefit_3y_k, b.cost_3y_k, b.return_per_dollar,
           b.npv_k + coalesce(u.npv_k, 0) as case_npv_k,
           i.build_k + r.fix_cost_k as first_year_ask_k
    from {{ ref('initiatives') }} i
    join {{ ref('int_readiness') }} r on r.initiative_id = i.id
    join {{ ref('mart_business_case') }} b on b.initiative_id = i.id
    left join unlocked u on u.id = i.id
),
-- a shared foundation is judged together with the ready work it unlocks
-- shared foundations rank first because other initiatives cannot start without them
ranked as (
    select *,
           sum(first_year_ask_k) over (
               order by (id in (select depends_on from {{ ref('initiatives') }} where depends_on is not null)) desc,
                        return_per_dollar desc, id
           ) as running_ask_k
    from base
    where case_npv_k > 0 and gates_failed = 0
),
within_budget as (
    select k.id from ranked k cross join {{ ref('scenario') }} s where k.running_ask_k <= s.budget_k
)
select b.id, b.name, b.sponsor, b.announced, b.summary, b.experience, b.quarters, b.depends_on,
       b.readiness, b.gates_failed, b.failed_gates, b.fix_cost_k, b.npv_k, b.benefit_3y_k, b.cost_3y_k,
       b.first_year_ask_k,
       case when b.case_npv_k <= 0 then 'Stop'
            when b.gates_failed > 0 then 'Pause'
            when b.id not in (select id from within_budget) then 'Later'
            when b.depends_on is not null and b.depends_on not in (select id from within_budget) then 'Later'
            else 'Fund' end as decision,
       case when b.case_npv_k <= 0 then 'Costs more over three years than it returns'
            when b.gates_failed > 0 then 'Fix first: ' || b.failed_gates
            when b.id not in (select id from within_budget) then 'Ready, but the budget is used up by stronger cases'
            when b.depends_on is not null and b.depends_on not in (select id from within_budget)
                then 'Waits for the data platform, which is not funded'
            when b.npv_k <= 0 then 'Funded for the work it unlocks'
            else 'Pays back and passes every gate' end as reason
from base b
