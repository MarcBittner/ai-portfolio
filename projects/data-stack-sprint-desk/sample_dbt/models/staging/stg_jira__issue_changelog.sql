select * from {{ source('jira', 'issue_changelog') }}
