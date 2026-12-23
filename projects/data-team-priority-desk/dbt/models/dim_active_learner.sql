-- The one definition of "active learner": finished a module or skill check in the last 30 days.
select learner_id, account_id,
    last_login_on >= date '{{ var("as_of") }}' - 90 as counted_by_login_90_days,
    coalesce(last_completion_on >= date '{{ var("as_of") }}' - 7, false) as counted_by_finished_7_days,
    coalesce(last_completion_on >= date '{{ var("as_of") }}' - 30, false) as is_active
from {{ ref('learners') }}
