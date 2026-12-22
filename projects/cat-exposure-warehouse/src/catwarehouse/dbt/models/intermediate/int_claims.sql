-- depends_on: {{ ref('int_rejected_rows') }}
select c.* from {{ ref('stg_claims') }} c
{% if var('hold_bad_rows') %}
where not exists (
    select 1 from {{ ref('int_rejected_rows') }} r
    where r.record_type = 'claim' and r.record_id = c.claim_id
)
{% endif %}
