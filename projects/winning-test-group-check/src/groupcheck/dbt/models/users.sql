-- One row for each user. A second first opening does not count twice, and the
-- phone, language, source and app version are those of the first opening.
with opened as (
    select
        user_id,
        min(seconds) as opened_at,
        arg_min(phone, seconds) as phone,
        arg_min(language, seconds) as language,
        arg_min(source, seconds) as source,
        arg_min(app_age, seconds) as app_age
    from {{ source('app', 'raw_events') }}
    where event = 'first_open'
    group by user_id
),
shown as (
    select user_id, arg_min(version, seconds) as version
    from {{ source('app', 'raw_events') }}
    where event = 'version_shown'
    group by user_id
),
trials as (
    select user_id, min(seconds) as trial_at
    from {{ source('app', 'raw_events') }}
    where event = 'trial_started'
    group by user_id
)
select
    opened.*,
    shown.version,
    trials.trial_at,
    coalesce(trials.trial_at - opened.opened_at <= 7 * 86400, false) as started_trial
from opened
join shown using (user_id)
left join trials using (user_id)
