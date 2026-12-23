select lower(trim(email)) as email, job_family, start_date
from {{ source('raw', 'employment') }}
