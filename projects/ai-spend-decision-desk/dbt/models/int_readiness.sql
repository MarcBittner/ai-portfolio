-- lineage, privacy, model_risk and owner_adoption are gates: one below the bar holds the initiative
with scored as (
    select c.*, c.score < s.readiness_bar as below_bar,
           c.control in ('lineage', 'privacy', 'model_risk', 'owner_adoption') as is_gate
    from {{ ref('controls') }} c cross join {{ ref('scenario') }} s
)
select initiative_id,
       round(avg(score), 1) as readiness,
       count(*) filter (where below_bar and is_gate) as gates_failed,
       coalesce(string_agg(replace(control, '_', ' '), ', ' order by control) filter (where below_bar and is_gate), '') as failed_gates,
       coalesce(sum(fix_cost_k) filter (where below_bar), 0) as fix_cost_k
from scored
group by initiative_id
