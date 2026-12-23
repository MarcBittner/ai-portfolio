-- The first rebuild resolved health plan records only; each clinic record stayed its own person.
select
    source_id,
    {% if var('match_by_person') %}
    person_id,
    {% else %}
    case when source_system = 'health plan' then person_id else source_id end as person_id,
    {% endif %}
    birth_date,
    sex
from {{ source('raw', 'members') }}
