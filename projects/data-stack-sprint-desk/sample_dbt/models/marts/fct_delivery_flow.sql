select i.id as issue_id, min(c.changed_at) as started_at, max(c.changed_at) as finished_at
from {{ ref('stg_jira__issue') }} i
join {{ ref('stg_jira__issue_changelog') }} c on c.issue_id = i.id
group by 1
