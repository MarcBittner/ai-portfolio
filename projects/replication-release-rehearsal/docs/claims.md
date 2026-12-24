# What backs the numbers in the README

- "The task shows 1 table in error." | tests/test_rehearsal.py:17 | pytest test_release_118_breaks_five_tables_and_the_task_shows_one
- "The comparison finds 5 problems, and 2 of the 3 reports are wrong." | tests/test_api.py:23 | pytest test_guided_path_of_the_readme, and the guided path in Chromium
- "Press **Use the first fix for all 6**, then **Rehearse again**." | tests/test_api.py:23 | pytest test_guided_path_of_the_readme, and the guided path in Chromium
- "Each row and each report match." | tests/test_rehearsal.py:51 | pytest test_first_fixes_make_the_release_pass
- "New notes arrive whole, but 2 old ones stay cut." | tests/test_rehearsal.py:58 | pytest test_after_the_release_a_setting_alone_does_not_repair_old_notes
- "They run as a role without rights on the server, for up to 4 seconds each." | src/rehearsal/cluster.py:66 | pytest test_the_release_runs_as_a_role_without_rights
- "Two copies together may take 30 MB." | src/rehearsal/run.py:18 | a release that joins case_notes with itself was refused
- "A release has up to 30 statements." | src/rehearsal/sqlguard.py:7 | pytest test_thirty_statements_and_no_more
