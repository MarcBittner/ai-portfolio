-- Fails when a topic word, a document path or a full address reaches anything analysts read.
with shown as (
    select 'stg_events' as model, concat_ws(' ', event_type, user_id, device_id, insert_id, checkout_version, sent_from, page_type) as text
    from {{ ref('stg_events') }}
    union all
    select 'stg_bills', concat_ws(' ', bill_id, status, user_id, product) from {{ ref('stg_bills') }}
    union all
    select 'fct_first_paid_bills', concat_ws(' ', user_id, bill_id) from {{ ref('fct_first_paid_bills') }}
    union all
    select 'fct_trials', user_id from {{ ref('fct_trials') }}
    union all
    select 'fct_gap_walk', concat_ws(' ', user_id, cause) from {{ ref('fct_gap_walk') }}
    union all
    select 'fct_membership_paid_events', concat_ws(' ', event_type, user_id, device_id, insert_id, event_properties)
    from {{ ref('fct_membership_paid_events') }}
)

select model, text
from shown
where regexp_matches(lower(text), 'divorce|eviction|bankruptcy|custody|immigration|probate|/documents/|://')
