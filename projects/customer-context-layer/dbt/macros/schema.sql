{% macro generate_schema_name(custom_schema_name, node) -%}
  {{ custom_schema_name | trim if custom_schema_name else target.schema }}
{%- endmacro %}

{% macro norm_email(column) -%}
  nullif(regexp_replace(lower(trim({{ column }})), '\+[^@]*@', '@'), '')
{%- endmacro %}

{% macro norm_phone(column) -%}
  nullif(right(regexp_replace(coalesce({{ column }}, ''), '[^0-9]', '', 'g'), 10), '')
{%- endmacro %}

{% macro customer_360(bridge) %}
with rec as (
  select b.person_id, r.* from {{ bridge }} b join {{ ref('records') }} r using (record_id)
),
people as (
  select person_id,
         count(*) as record_count,
         string_agg(distinct source, ', ' order by source) as sources,
         coalesce(max(case when source = 'crm' then first_name || ' ' || last_name end),
                  max(first_name || ' ' || last_name), 'Unknown visitor') as display_name,
         max(case when source = 'crm' then split_part(record_id, ':', 2) end) as crm_id,
         max(email) as email,
         max(phone) as phone,
         arg_max(email_consent, consent_on) filter (where email_consent is not null) as email_consent
  from rec group by person_id
),
spend as (
  select rec.person_id, sum(o.amount) as lifetime_value, count(*) as orders, max(o.ordered_on) as last_order_on
  from rec join {{ ref('stg_orders') }} o on rec.record_id = 'order:' || o.order_id group by 1
),
carts as (
  select rec.person_id, max(e.happened_on) as cart_on, arg_max(e.item, e.happened_on) as cart_item
  from rec join {{ ref('stg_events') }} e on rec.record_id = 'web:' || e.device_id
  where e.event_type = 'add_to_cart' group by 1
)
select p.person_id, p.display_name, p.crm_id, p.email, p.phone, p.record_count, p.sources,
       coalesce(p.email_consent, false) as email_consent,
       coalesce(s.lifetime_value, 0) as lifetime_value,
       coalesce(s.orders, 0) as orders,
       s.last_order_on,
       case when c.cart_on is not null and (s.last_order_on is null or s.last_order_on < c.cart_on)
            then c.cart_item end as open_cart_item
from people p
left join spend s using (person_id)
left join carts c using (person_id)
{% endmacro %}
