# Where the README's claims are backed

- "the red headline: Juniper misses its go-live by 5 working days, Cobalt holds." | src/podplan/schedule.py:111 | tests/test_api.py test_the_guided_path; by hand: file Thu 18 Mar, map 19 to 24, join 25 to 30 (26 is a holiday), alerts 31 to 2 Apr, audit 5 to 8 Apr, next go-live day Tue 13 Apr
- "It leaves Juniper late and makes Cobalt miss its date by 3 working days." | src/podplan/moves.py:159 | test_the_guided_path for the lost date, the 3 days read from the page after pressing Try it
- "The row count and the units match the control totals, yet 3 of 6 checks fail." | src/podplan/dispense.py:13 | tests/test_api.py test_the_file_fails_and_the_corrected_one_brings_the_date_back
- "Both dates hold, and the app names the last day for the corrected file: Mon 29 Mar." | src/podplan/moves.py:222 | test_the_guided_path; by hand: retest Tue 30 Mar, audit 31 Mar to Mon 5 Apr, go-live Tue 6 Apr
- "Juniper is one day late again." | src/podplan/schedule.py:111 | test_the_guided_path with the file on 30 March
- "Every date holds without any move." | src/podplan/static/app.js:264 | pressed in Chromium at 1360 and 390 px; test_the_file_fails_and_the_corrected_one_brings_the_date_back
- "Each candidate is applied to the full plan and scheduled again, for all implementations." | src/podplan/moves.py:155 | tests/test_moves.py test_the_move_that_saves_one_and_sinks_the_other_loses
- "First comes a move that keeps the dates inside scope and SOW hours." | src/podplan/moves.py:163 | tests/test_moves.py test_a_contract_neutral_move_beats_a_change_request_and_hours_over_the_sow_need_one
- "It tries moves on the tasks that hold a late date back, so it can miss a better one elsewhere." | src/podplan/moves.py:120 | compared with every single move on 2384 random late plans of 8 tasks: 8 had a better single move that was not offered
- "Other open files are taken to come as planned." | src/podplan/moves.py:222 | tests/test_api.py test_two_files_to_come_are_not_promised_together
