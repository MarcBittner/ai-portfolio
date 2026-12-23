with records as (
    select 'Maxio' as source, subscription_id as source_key, sf_id, name, email_domain, zip
    from {{ ref('stg_subscriptions') }}
    union all
    select 'NetSuite', invoice_id, null, name, null, zip from {{ ref('stg_invoices') }}
    union all
    select 'Stripe', payment_id, null, null, email_domain, null from {{ ref('stg_payments') }}
    union all
    select 'Gong', id, null, null, email_domain, null from {{ source('raw', 'gong_calls') }}
    union all
    select 'Help desk', id, null, null, email_domain, null from {{ source('raw', 'support_tickets') }}
    union all
    select 'Product', id, null, null, email_domain, null from {{ source('raw', 'product_usage') }}
),

accounts as (
    select
        id as sf_id,
        name,
        zip,
        email_domain,
        regexp_replace(lower(name), '[^a-z0-9]', '', 'g') as name_key
    from {{ source('raw', 'sf_accounts') }}
),

direct as (
    select distinct
        r.source,
        r.source_key,
        r.name,
        r.email_domain,
        r.zip,
        coalesce(d.sf_id, r.sf_id, e.sf_id, n.sf_id) as sf_id,
        case
            when d.sf_id is not null then 'Confirmed by a person'
            when r.sf_id is not null then 'CRM id on the record'
            when e.sf_id is not null then 'Email domain'
            when n.sf_id is not null then 'Name and postcode'
        end as rule
    from records as r
    left join {{ source('raw', 'identity_decisions') }} as d
        on r.source = d.source and r.source_key = d.source_key
    left join accounts as e on r.email_domain = e.email_domain
    left join accounts as n
        on regexp_replace(lower(r.name), '[^a-z0-9]', '', 'g') = n.name_key and r.zip = n.zip
),

suggestions as (
    select
        r.source,
        r.source_key,
        a.sf_id as suggested_sf_id,
        round(jaro_winkler_similarity(lower(r.name), lower(a.name)), 2) as name_similarity
    from direct as r
    inner join accounts as a on r.zip = a.zip
    where r.sf_id is null
    qualify row_number() over (
        partition by r.source, r.source_key order by jaro_winkler_similarity(lower(r.name), lower(a.name)) desc
    ) = 1
)

select
    direct.*,
    suggestions.suggested_sf_id,
    suggestions.name_similarity
from direct
left join suggestions
    on direct.source = suggestions.source and direct.source_key = suggestions.source_key
