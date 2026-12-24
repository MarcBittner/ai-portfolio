# Claims in the README and what was run

Browser checks ran in Chromium at 1360 and 390 px against the container.

- "The first screen reads "Do not press rollback yet. Repair first, then roll back: 11 min."" | tests/test_rehearsal.py:79 | test_repair_first_is_clean_at_every_step_and_is_the_advice; by hand from settings.yaml: flag 1, pause 1, secret 1, SQL 1, Argo CD 4, ECS 3 = 11; read in the browser
- "Below it, **Press rollback** is rehearsed: Argo CD refuses, two API queries fail with MySQL errors 1364 and 1054, and 10% of app calls lose their route." | src/rollbackpath/rehearse.py:80 | test_pressing_rollback_is_refused_and_would_break_the_old_release; by hand from mobile/calls.csv: 20,400 of 204,000 calls = 10%
- "Eight steps, none of which breaks anything." | tests/test_rehearsal.py:77 | test_repair_first_is_clean_at_every_step_and_is_the_advice; one step still asks for a look at rows with a new value
- "The old release is back after 11 min, and all is done after 25 min." | tests/test_rehearsal.py:245 | test_the_revert_needs_a_new_image_because_the_old_one_lacks_the_migration_file; by hand: 11, merge 1, image build 12, auto-sync 1 = 25
- "The advice becomes "Do not roll back. Ship the hotfix, 10 min."" | src/rollbackpath/plan.py:244 | test_a_quick_hotfix_beats_the_repair; read in the browser
- "Picks the fastest way out that passed its rehearsal, or your hotfix if that is faster" | src/rollbackpath/plan.py:243 | test_a_quick_hotfix_beats_the_repair (10 min wins, 12 min loses against 11), test_a_flag_that_leaves_other_errors_standing_is_not_the_answer
- "17 files you can paste over or upload: Argo CD, Kubernetes, ECS, ECR, Terraform plan, MySQL, OpenAPI, flags, app calls, time estimates" | src/rollbackpath/bundle.py:17 | counted the entries: 17
- "**Model SQL is used only after five checks.**" | src/rollbackpath/ai.py:27 | test_a_wrong_model_never_reaches_the_plan; a stand-in model that first renames the column was rejected and corrected in the browser
- "91 cases and every sample statement were run on it." | tests/mysql_cases.yaml:1 | counted: 57 statements and 34 schema changes = 91; tests/record_mysql.py run again on MySQL 8.0.46 gave the same answers; tests/test_mysql_agreement.py
- "600 KB per request, 1,500 statements per file, 60 model calls an hour." | src/rollbackpath/main.py:17 | test_wrong_input_gets_a_sentence_not_a_crash; src/rollbackpath/bundle.py:42 and src/rollbackpath/ai.py:16 hold the other two limits
- "Before a merge, the same check ends with 1 when no rehearsed rollback works" | src/rollbackpath/__main__.py:30 | test_command_line_stops_a_release_that_cannot_be_taken_back
