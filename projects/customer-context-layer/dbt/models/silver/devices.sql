-- A device with two logins is shared: it gets no email, so it cannot merge two people.
select device_id, count(distinct email) as logins, case when count(distinct email) = 1 then max(email) end as email
from {{ ref('stg_events') }} group by device_id
