-- The old warehouse job, kept as written. It counts reversed claims, which is a fault it has always had.
with people as (
    select person_id, min(birth_date) as birth_date, min(sex) as sex from raw.members group by person_id
),
claims as (
    select m.person_id, c.* exclude (source_id) from raw.claims c join raw.members m using (source_id)
),
denominator as (
    select distinct 'diabetes_test' as measure, person_id from claims where icd10 like 'E10%' or icd10 like 'E11%'
    union all
    select distinct 'bp_control', person_id from claims where icd10 = 'I10'
    union all
    select 'breast_screen', person_id from people
    where sex = 'F' and date_diff('year', birth_date, date '2025-12-31') between 50 and 74
),
last_bp as (
    select m.person_id, v.systolic, v.diastolic from raw.vitals v join raw.members m using (source_id)
    qualify row_number() over (partition by m.person_id order by v.reading_date desc) = 1
),
numerator as (
    select distinct 'diabetes_test' as measure, m.person_id from raw.labs l join raw.members m using (source_id)
    where l.loinc = '4548-4'
    union all
    select 'bp_control', person_id from last_bp where systolic < 140 and diastolic < 90
    union all
    select distinct 'breast_screen', person_id from claims where cpt = '77067'
)
select d.measure, d.person_id, n.person_id is not null as met
from denominator d left join numerator n using (measure, person_id)
order by d.measure, d.person_id
