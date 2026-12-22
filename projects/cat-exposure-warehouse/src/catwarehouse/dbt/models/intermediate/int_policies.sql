-- depends_on: {{ ref('int_rejected_rows') }}
with policies as (
    select * from {{ ref('stg_policy_admin') }}
    union all
    select * from {{ ref('stg_partner_bordereau') }}
),
numbered as (
    select *, row_number() over (partition by policy_id order by source_system, effective_date) as copy_no
    from policies
)
select p.* from numbered p
{% if var('hold_bad_rows') %}
where not exists (
    select 1 from {{ ref('int_rejected_rows') }} r
    where r.record_type = 'policy' and r.record_id = p.policy_id and r.copy_no = p.copy_no
)
{% endif %}
