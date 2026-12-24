# Claims

Sentences of the README, where the code backs them, and what was run.

- "renaming a stage stops the renewal letter for 20 clients, and no error is shown" | tests/test_release.py:36 | `pytest`; by hand: 16 renewals become Quoted next week, and 4 are Quoted without a letter and get edited
- "Two automations set the same priority back and forth." | tests/test_release.py:73 | `pytest`: the 10 renewals from $40,000 to $49,999 never settle when CR-105 goes alone
- "Three changes stay in, with two small file fixes." | tests/test_release.py:97 | `pytest`; by hand: Ines 2 + 1 + 1.5 = 4.5 hours, Tobias 2.5
- "Tobias would need 5.5 hours and has 5." | tests/test_release.py:100 | `pytest`; by hand: 2 + 1 for the merge + 2.5
- "A fourth change goes in, with the two versions of one flow combined." | tests/test_release.py:103 | `pytest`, with 6 hours for Tobias
- "ends it: the second file had wiped out the new limit in the first" | src/releasedesk/release.py:431 | `pytest` test_a_loop_names_the_fix_of_another_problem_that_ends_it, and pressed in the browser
- "The same goes for an empty week or an event that already fails today." | tests/test_release.py:184 | `pytest` test_no_all_clear_when_the_week_cannot_be_run, seven kinds of bad input
- "The server drops the files after each answer" | src/releasedesk/main.py:101 | `pytest` test_no_file_of_a_visitor_stays_in_memory
- "A loop is called after 8 rounds." | src/releasedesk/simulate.py:6 | read; the loop in the sample stops at this limit, `pytest` test_two_automations_that_disagree_never_settle
