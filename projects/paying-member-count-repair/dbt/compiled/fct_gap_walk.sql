with messages as (
    select user_id, count(*) as messages
    from "warehouse"."main"."stg_events"
    where event_type = 'Membership Started'
        and cast(timezone('America/Los_Angeles', timezone('UTC', event_time_utc)) as date) >= date '2025-12-01'
        and cast(timezone('America/Los_Angeles', timezone('UTC', event_time_utc)) as date) < date '2025-12-01' + interval 1 month
    group by user_id
),

first_paid as (
    select user_id, paid_date_pacific from "warehouse"."main"."fct_first_paid_bills"
),

finance as (
    select user_id from first_paid where paid_date_pacific >= date '2025-12-01' and paid_date_pacific < date '2025-12-01' + interval 1 month
),

refused as (
    select distinct user_id from "warehouse"."main"."stg_bills" where status = 'card_refused'
),

people as (
    select user_id from messages
    union
    select user_id from finance
)

select
    people.user_id,
    coalesce(messages.messages, 0) as messages,
    (finance.user_id is not null)::integer as in_finance,
    -- the order is the rule: the first cause that fits takes the person
    case
        when finance.user_id is not null and messages.user_id is not null then 'kept'
        when finance.user_id is not null and trials.trial_date_pacific < date '2025-12-01' then 'trial_november'
        when finance.user_id is not null then 'unexplained'
        when trials.user_id is null and refused.user_id is not null then 'card_refused'
        when first_paid.paid_date_pacific < date '2025-12-01' then 'member_before'
        when trials.user_id is not null and first_paid.paid_date_pacific >= date '2025-12-01' + interval 1 month then 'bill_in_january'
        when trials.user_id is not null and first_paid.user_id is null then 'no_bill_paid'
        else 'unexplained'
    end as cause
from people
left join messages on messages.user_id = people.user_id
left join finance on finance.user_id = people.user_id
left join first_paid on first_paid.user_id = people.user_id
left join "warehouse"."main"."fct_trials" as trials on trials.user_id = people.user_id
left join refused on refused.user_id = people.user_id
