-- Returns the visit and the kind of identifier, never the value.
select visit_id,
    case
        when regexp_matches(note, '\b\d{3}-\d{2}-\d{4}\b') then 'social security number'
        when regexp_matches(note, '(\(\d{3}\)\s*|\b\d{3}[-. ])\d{3}[-. ]\d{4}\b') then 'phone number'
        else 'email address'
    end as found
from {{ ref('stg_visits') }}
where regexp_matches(note, '\b\d{3}-\d{2}-\d{4}\b')
    or regexp_matches(note, '(\(\d{3}\)\s*|\b\d{3}[-. ])\d{3}[-. ]\d{4}\b')
    or regexp_matches(note, '[^\s@]+@[^\s@]+\.[A-Za-z]{2,}')
