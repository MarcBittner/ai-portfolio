# What backs the README

- "Five of 8 changes can go." | tests/test_api.py:31 | pytest, and Reset sample data in the browser at 1360 and 390 px
- "The database patch now goes on Thursday, and the virtual machine hosts wait for a later week, which their deadline allows." | tests/test_api.py:96 | pytest, and Do this in the browser: Patch Customer database on Thursday, Patch Virtual machine hosts waits
- "A change due this week, or before its system is next open, is worth 100 points, a late one 50, another one due next week 30, the rest 10." | src/nightcover/planner.py:215 | test_a_change_with_no_open_night_left_before_its_deadline_counts_as_due_this_week and other weeks worked out by hand
- "One of the two on call has to know the system alone, or have a runbook that was tried in the last 180 days." | src/nightcover/planner.py:143 | test_runbook_helps_only_when_it_was_tried_in_the_last_180_days
- "Without a restore tested in the last 90 days the change waits." | src/nightcover/planner.py:164 | test_restore_not_tested_for_90_days_blocks
- "Critical 15 days after the advisory, important 30, moderate 90, low 180." | src/nightcover/advisories.py:9 | test_reads_an_advisory_and_works_out_the_due_date; by hand: critical, 4 June and 15 days is 19 June
- "Limits: 10 people, 12 systems, 14 changes and one week." | src/nightcover/models.py:65 | Lists over the limit are refused with 422
