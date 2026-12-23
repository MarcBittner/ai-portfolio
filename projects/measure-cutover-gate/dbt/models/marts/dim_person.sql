select person_id, source_id, birth_date, sex
from {{ ref('stg_identity') }}
{% if var('match_by_person') %}
qualify row_number() over (partition by person_id order by source_id desc) = 1
{% endif %}
