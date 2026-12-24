# Claims in the README and what backs them

- "it fixes 2 test requests and breaks 3" | src/releasebench/engine.py:358 | test_one_line_edit_fixes_two_and_breaks_three; by hand: R02 and R03 fixed, R04, R05 and R13 broken; 10 - 3 + 2 = 9 pass, as on the page
- "One stop is left: R06 is a second order in a month and would still be bought on the card." | src/releasebench/sample.py:84 | by hand: $8,900 + $7,400 = $16,300, 26 days apart, above $15,000; pressed in the browser at 1360 and 390 px
- "Each step runs a second time on the right inputs." | src/releasebench/engine.py:289 | test_two_faults_in_one_request_are_both_named, test_replay_shows_a_second_fault_that_remains
- "A request passes only when the four steps are right, so a correct route from a wrong total still fails." | src/releasebench/engine.py:293 | test_right_route_from_a_wrong_total_is_not_a_pass
- "A broken test stops the release." | src/releasebench/main.py:164 | test_release_is_refused_then_opens_after_the_repair (409, then 200); a rollback is the named exception
- "So does a request wrongly sent to the card, a prompt line that only the model reads when no model tested it, and a model run with missing answers." | src/releasebench/engine.py:384 | test_a_line_only_the_model_reads_cannot_go_out_on_the_rule_runner_alone, test_a_model_run_with_stand_ins_cannot_be_published; a model address that hangs and one that is dead, in the browser
- "Code checks that the total and the vendor stand in the quoted words." | src/releasebench/ai.py:110 | test_a_bad_reading_is_asked_again_and_then_replaced_by_the_rules
- "Code compares the total with the limit, and a model reply that names another route or an unknown dollar amount is thrown away." | src/releasebench/engine.py:202 | test_a_reply_that_says_something_else_is_replaced_by_the_template, test_orders_in_the_email_cannot_change_the_decision
- "40 tests, 6,000 characters per email, 600 model calls an hour (MODEL_CALLS_PER_HOUR)." | src/releasebench/models.py:88 | test_wrong_input_is_named_not_crashed_on; the call limit is in src/releasebench/ai.py:81
- "15 requests and 8 handbook paragraphs." | src/releasebench/sample.py:6 | counted in the answer of /api/sample
