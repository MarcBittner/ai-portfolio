with usage as (
    select account_id,
        avg(active_learners) filter (where week_start >= date '{{ var("as_of") }}' - 28) as active_recent,
        avg(active_learners) filter (where week_start < date '{{ var("as_of") }}' - 28) as active_before,
        sum(skill_checks_passed) filter (where week_start >= date '{{ var("as_of") }}' - 28) * 1.0
            / sum(skill_checks_taken) filter (where week_start >= date '{{ var("as_of") }}' - 28) as pass_rate
    from {{ ref('weekly_usage') }}
    group by 1
), tickets as (
    select account_id, count(*) filter (where status = 'open') as open_tickets
    from {{ ref('tickets') }}
    group by 1
), joined as (
    select a.account_id, a.account_name, a.segment, a.annual_value_usd, a.seats,
        date_diff('day', date '{{ var("as_of") }}', a.renewal_on) as days_to_renewal,
        greatest(0, round(100 * (1 - u.active_recent / u.active_before)))::integer as usage_drop_pct,
        round(100 * u.pass_rate)::integer as pass_rate_pct,
        coalesce(t.open_tickets, 0)::integer as open_tickets
    from {{ ref('accounts') }} a
    join usage u using (account_id)
    left join tickets t using (account_id)
)
select *,
    case
        when days_to_renewal <= 90 and usage_drop_pct >= 25 then 'act now'
        when usage_drop_pct >= 25 or (days_to_renewal <= 90 and open_tickets >= 3) then 'watch'
        else 'steady'
    end as risk
from joined
