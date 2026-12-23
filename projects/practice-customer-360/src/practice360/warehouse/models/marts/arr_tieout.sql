select
    (select coalesce(sum(mrr) * 12, 0) from {{ ref('stg_subscriptions') }} where status = 'active') as billing_arr,
    (select coalesce(sum(arr), 0) from {{ ref('customer360') }}) as practice_arr,
    (select coalesce(sum(crm_arr), 0) from {{ source('raw', 'sf_accounts') }}) as crm_arr
