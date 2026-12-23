select * from {{ ref('weekly_usage') }} where skill_checks_passed > skill_checks_taken
