# Where the README's stronger sentences come from

- "Five changes in 8.5 days would close every path, but would stop the quarterly export." | tests/test_api.py:30 | test_guided_path
- "The export ran 70 days ago, and 30 days of log could not show it." | tests/test_plan.py:41 | test_thirty_days_look_cheaper_and_stop_the_quarter_job
- "At 11.5 days every path is closed and nothing in the log stops." | tests/test_api.py:35 | test_guided_path
- "In the sample, with the whole log, cutting all 18 permissions to what was used takes 15.5 days and still leaves 3 of 4 jewels open." | tests/test_api.py:44 | test_usual_clean_up_costs_more_and_leaves_ways_open
- "Before a plan is shown, the app writes its changes into copies of the files, reads the permissions again and looks for a path." | src/cutplan/plan.py:79 | test_whole_log_worked_out_by_hand, test_changed_files_can_be_read_back_and_say_the_same
- "You may plan from 30 days, but the check uses each day in the log." | src/cutplan/plan.py:182 | test_thirty_days_look_cheaper_and_stop_the_quarter_job
- "It proves nothing about what is outside the files." | src/cutplan/load.py:282 | read the loader: the four pasted texts are the only input
- "It cannot notice a file you forgot." | src/cutplan/load.py:263 | removed the pod-starting role together with its binding: the plan came out without a warning
