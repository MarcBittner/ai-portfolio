with events as (
    select
        member_id,
        bool_or(event_name = 'group_session_viewed') as viewed,
        bool_or(event_name = 'group_session_signed_up') as signed_up,
        bool_or(event_name = 'group_session_attended') as attended
    from {{ ref('stg_mixpanel__events') }}
    group by member_id
)

select
    m.member_id,
    m.employer,
    coalesce(e.viewed, false) as viewed,
    coalesce(e.signed_up, false) as signed_up,
    coalesce(e.attended, false) as attended,
    coalesce(s.clicked, false) as clicked_launch_email
from {{ ref('stg_benefits__members') }} as m
left join events as e on e.member_id = m.member_id
left join {{ ref('stg_iterable__sends') }} as s on s.member_id = m.member_id
