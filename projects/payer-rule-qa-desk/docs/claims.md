# Claims

- "You see what you caught, the chart line that proves it and what would have gone out." | engine.py score | test_audit_counts_caught_missed_and_false_alarms, test_overcounted_therapy_would_have_gone_out_as_ready
- "A change with no written source sends its cases to a person." | engine.py change | test_rule_change_flips_cases_and_needs_a_source
- "Field accuracy and completeness across the six charts, with the query that counts them." | engine.py METRICS_SQL | test_metrics_match_the_case_data
- "Nothing typed is kept." | api.py | read: no store, no log of bodies
