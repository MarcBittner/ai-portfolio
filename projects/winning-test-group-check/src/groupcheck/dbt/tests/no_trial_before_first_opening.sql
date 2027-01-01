select user_id
from {{ ref('users') }}
where trial_at < opened_at
