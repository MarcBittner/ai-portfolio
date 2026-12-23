with m as (
    select *, round(100.0 * actual_benefit_k / planned_benefit_k) as benefit_pct,
           round(100.0 * weekly_users / planned_users) as adoption_pct,
           round(100.0 * actual_spend_k / planned_spend_k) as spend_pct
    from {{ ref('delivery') }}
)
select name, quarters_live, benefit_pct, adoption_pct, spend_pct,
       case when adoption_pct < 40 then 'Stop and redesign'
            when benefit_pct < 80 or spend_pct > 115 then 'Intervene'
            else 'On track' end as verdict,
       case when adoption_pct < 40 then 'Built but not used. Freeze new scope and go back to the teams it was meant for.'
            when benefit_pct < 80 or spend_pct > 115 then 'Agree a 30 day recovery plan with the sponsor: what changes, who owns it, what is cut.'
            else 'Keep the cadence and report the measured benefit.' end as next_step
from m
