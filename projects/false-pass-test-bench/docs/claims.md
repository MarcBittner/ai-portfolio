# Claims and what was run

- "The page opens with 6 of 6 tests passed on build 4.2.0, and good evidence for only 1 of 7 requirements." | src/falsepass/sample.py:4, src/falsepass/judge.py:80 | `test_all_green_but_one_requirement_has_good_evidence`, against a table worked out by hand; read on the page
- "Its test looks at data 50 ms and 250 ms old." | src/falsepass/sample.py:39 | read in TC-201: wait 50, read, wait 200, read
- "The test now catches all 6 broken systems." | src/falsepass/systems.py:66 | `test_strengthening_uncovers_the_defects_the_green_run_hid`; read on the page as 6 of 6
- "The script shrinks to the three steps that still show the fault." | src/falsepass/defect.py:54 | `test_defect_report_gives_the_shortest_steps_that_still_fail`; the report reads write, wait 101, assert
- "The build turns out to break SYS-102, SYS-201 and SYS-203." | src/falsepass/systems.py:11 | `test_strengthening_uncovers_the_defects_the_green_run_hid`; read on the page
- "Press Run all tests: the three defects are gone, and SYS-202 is newly broken." | src/falsepass/systems.py:11 | the same test on build 4.2.1; read on the page
- "Build 4.2.2 passes all 7 tests." | src/falsepass/systems.py:11 | the same test on build 4.2.2, and a walk through the page after Add all missing checks
- "It must fail on the listed broken systems, and pass on three that meet the requirement: typical, fastest and slowest allowed." | src/falsepass/judge.py:41, src/falsepass/systems.py:58 | `test_no_defect_report_for_a_test_that_is_itself_wrong` and `test_written_checks_are_complete_at_the_ends_of_every_range`
- "TC-301 demands a takeover at exactly 260 ms where 250 to 300 is allowed, so it is marked Test is wrong." | src/falsepass/sample.py:54 | `test_all_green_but_one_requirement_has_good_evidence`; the typical system takes over at (250 + 300) / 2 = 275 ms
- "Change 100 ms to 80 ms and the limits move." | src/falsepass/systems.py:66 | `test_changed_requirement_makes_a_good_test_wrong_and_the_build_late`
- "Remove "consecutive" and the counting rule turns round." | src/falsepass/systems.py:66 | `test_dropping_the_word_consecutive_turns_the_rule_round`
- "A number it has no use for is refused, with the reason." | src/falsepass/requirements.py:107 | `test_a_text_the_bench_would_read_wrongly_is_refused`, 14 texts; before this rule several were read with the wrong limit
- "If a system that meets the requirement fails the test too, the test is at fault, and no defect report is written." | src/falsepass/defect.py:73 | `test_no_defect_report_for_a_test_that_is_itself_wrong`
- "Each is run first, and added only when it catches a fault the test missed." | src/falsepass/assist.py:137 | `test_strengthen_changes_nothing_when_nothing_is_missing`
- "What good evidence means here: the test catches 3 to 6 listed faults, one at a time." | src/falsepass/systems.py:66 | counted: overrun 3, restart 4, takeover 4, misses 4 or 5, queue 5 or 6, age 6
- "Limits: 40 requirements, 60 tests, 8,000 characters per script, 60 seconds of simulated time per test; a cap on the work in one request." | src/falsepass/workspace.py:26, src/falsepass/module.py:14 | `test_bad_workspace_is_refused_in_plain_words`, `test_bench_refuses_what_it_does_not_have`, `test_a_workspace_built_to_be_slow_is_stopped`
