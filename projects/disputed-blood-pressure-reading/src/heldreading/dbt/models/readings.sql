-- One table of readings with source and version. "used" marks the one row that stands for a reading.
-- The rules have already said which records are one reading; a held reading carries no value.
with versions as (
    select * from {{ ref('stg_practice') }}
    union all select * from {{ ref('stg_outside') }}
    union all select * from {{ ref('stg_home') }}
)
select
    v.patient, v.source, v.number, v.version, v.status, v.day, v.setting,
    coalesce(o.used, false) as used,
    coalesce(o.held, false) as held,
    case when coalesce(o.held, false) then null else v.systolic end as systolic,
    case when coalesce(o.held, false) then null else v.diastolic end as diastolic
from versions v
left join raw_occasion o using (patient, source, number, version)
