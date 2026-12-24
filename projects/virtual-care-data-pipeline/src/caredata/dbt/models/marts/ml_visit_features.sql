-- Each feature uses only what had arrived by the visit start: claims by received_at, not service_date.
with v as (
    select visit_id, patient_key, started_at from {{ ref('stg_visits') }}
),

prior as (
    select v.visit_id, count(o.visit_id) as prior_visits_90d, max(o.started_at) as last_visit_used
    from v
    left join v o
        on o.patient_key = v.patient_key and o.started_at < v.started_at
        and o.started_at >= v.started_at - interval 90 day
    group by 1
),

hr as (
    select v.visit_id, round(avg(w.resting_hr), 1) as resting_hr_7d, max(w.taken_at) as last_reading_used
    from v
    left join {{ ref('stg_wearable') }} w
        on w.patient_key = v.patient_key and w.taken_at < v.started_at
        and w.taken_at >= v.started_at - interval 7 day
    group by 1
),

claims as (
    select
        v.visit_id,
        coalesce(sum(c.amount) filter (where c.received_at < v.started_at), 0) as claims_known_then,
        coalesce(sum(c.amount) filter (where c.service_date < cast(v.started_at as date)), 0)
            as claims_known_today,
        max(c.received_at) filter (where c.received_at < v.started_at) as last_claim_used
    from v
    left join {{ ref('stg_claims') }} c on c.patient_key = v.patient_key
    group by 1
)

select
    v.visit_id,
    v.patient_key,
    v.started_at as as_of,
    prior.prior_visits_90d,
    hr.resting_hr_7d,
    claims.claims_known_then,
    claims.claims_known_today,
    prior.last_visit_used,
    hr.last_reading_used,
    claims.last_claim_used,
    exists (
        select 1 from v n
        where n.patient_key = v.patient_key and n.started_at > v.started_at
        and n.started_at <= v.started_at + interval 30 day
    ) as followed_up_30d,
    v.started_at <= timestamp '2026-10-31' as label_complete
from v
join prior using (visit_id)
join hr using (visit_id)
join claims using (visit_id)
