-- Readings as practice sent them, every version, in millimeters of mercury.
select
    patient, 'practice' as source, number, version, status, day, setting, unit,
    round(systolic * case unit when 'kPa' then 7.50062 else 1 end)::integer as systolic,
    round(diastolic * case unit when 'kPa' then 7.50062 else 1 end)::integer as diastolic
from raw_practice
