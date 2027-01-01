select * from {{ ref('readings') }} where held and (systolic is not null or diastolic is not null)
