select * from {{ source('jira', 'issue') }}
