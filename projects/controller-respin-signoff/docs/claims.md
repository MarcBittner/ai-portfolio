# Claims in the README and where they are proven

- "The tracker shows 67 of 67 passed, but only 6 of them count." | src/respin/carry.py:75 | pytest tests/test_carry.py::test_the_sample_loses_61_of_67
- "RC5 is on track, and the last test ends 45 minutes before the go/no-go." | src/respin/schedule.py:26 | pytest tests/test_plan.py::test_the_guided_path_ends_ready_to_sign (Tue 09:15, go/no-go Tue 10:00)
- "For the same reason it will not leave out a safety fix to save time." | src/respin/plan.py:73 | pytest tests/test_plan.py::test_the_safety_fix_cannot_be_left_out
- "**Update checks never carry over." | src/respin/carry.py:60 | pytest tests/test_carry.py::test_a_check_of_the_build_itself_never_moves
- "**Some faults cannot be known issues." | src/respin/plan.py:36 | pytest tests/test_plan.py::test_what_may_not_ship_as_a_known_issue
- "**People are not always the limit." | src/respin/plan.py:143 | pytest tests/test_plan.py::test_the_guided_path_ends_ready_to_sign
- "A known issue also excuses no failure once its fix is in the candidate." | src/respin/plan.py:153 | pytest tests/test_plan.py::test_a_known_issue_does_not_excuse_a_fix_that_failed
- "The second step needs its own update test on the same controller." | src/respin/files.py:327 | pytest tests/test_plan.py::test_an_update_steps_only_through_a_version_tested_on_that_controller
- "Large releases are checked one after another." | src/respin/main.py:18 | pytest tests/test_api.py::test_large_checks_wait_for_each_other
