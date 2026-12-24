-- depends_on: {{ ref('fct_time_to_care') }} {{ ref('ml_visit_features') }} {{ ref('fct_claims_by_patient') }}
select table_name, column_name
from information_schema.columns
where table_schema = 'main'
    and column_name in ('full_name', 'birth_date', 'phone', 'member_id')
    and table_name <> 'stg_patients'
