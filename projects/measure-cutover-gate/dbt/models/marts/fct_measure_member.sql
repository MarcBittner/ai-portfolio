with denominator as (
    select distinct 'diabetes_test' as measure, person_id from {{ ref('stg_claims') }}
    where icd10 like 'E11%' {% if var('include_type_1') %}or icd10 like 'E10%'{% endif %}
    union all
    select distinct 'bp_control', person_id from {{ ref('stg_claims') }} where icd10 = 'I10'
    union all
    select distinct 'breast_screen', person_id from {{ ref('dim_person') }}
    where sex = 'F' and date_diff('year', birth_date, date '2025-12-31') between 50 and 74
),
last_bp as (
    select i.person_id, v.systolic, v.diastolic
    from {{ source('raw', 'vitals') }} v
    join {{ ref('stg_identity') }} i using (source_id)
    qualify row_number() over (partition by i.person_id order by v.reading_date desc) = 1
),
numerator as (
    select distinct 'diabetes_test' as measure, i.person_id
    from {{ source('raw', 'labs') }} l
    join {{ ref('stg_identity') }} i using (source_id)
    where l.loinc = '4548-4'
    union all
    select 'bp_control', person_id from last_bp where systolic < 140 and diastolic < 90
    union all
    select distinct 'breast_screen', person_id from {{ ref('stg_claims') }} where cpt = '77067'
)
select d.measure, d.person_id, n.person_id is not null as met
from denominator d
left join numerator n using (measure, person_id)
