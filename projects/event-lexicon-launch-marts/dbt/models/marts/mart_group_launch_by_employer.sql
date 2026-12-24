with totals as (
    select
        employer,
        count(*) as eligible,
        count(*) filter (where viewed) as viewed,
        count(*) filter (where signed_up) as signed_up,
        count(*) filter (where attended) as attended,
        count(*) filter (where signed_up and clicked_launch_email) as signed_up_after_email
    from {{ ref('fct_group_session_funnel') }}
    group by employer
)

-- Client-facing: fewer than 11 sign-ups could identify a person, so those counts are withheld.
select
    employer,
    eligible,
    viewed,
    case when signed_up >= 11 then signed_up end as signed_up,
    case when signed_up >= 11 then attended end as attended,
    case when signed_up >= 11 then signed_up_after_email end as signed_up_after_email
from totals
