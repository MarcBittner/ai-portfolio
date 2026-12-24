# What backs the README

Run `pytest -q` from the project folder. Each line quotes a sentence, names the code, and says what was run.

- "The clear to close check promises 8 s and 27 of 320 requests are late." | tests/test_rules.py:197 | test_the_numbers_in_the_readme; counted again with a separate script on the downloaded sample traces
- "Under One request, call by call, one failed model call takes 9 s of a 14.13 s wait." | tests/test_rules.py:197 | same test; read off the page
- "The plan is refused: the model gets 95.8% right on average, but only 88.0% on faxed or handwritten pages." | src/budgetdesk/rules.py:109 | test_a_model_is_refused_on_its_weakest_slice_although_the_average_passes; by hand 766 of 800 and 176 of 200
- "Late requests in the first journey drop to 13, still too many, and every title commitment draft ends with a person." | tests/test_rules.py:197 | test_the_numbers_in_the_readme; ticked in a browser
- "Tick Give up on model-gateway/chat atlas-large after 2.75 s, for every journey." | src/budgetdesk/rules.py:60 | test_the_numbers_in_the_readme pins the label
- "It tests 21 plans and ticks two changes for two teams." | tests/test_rules.py:197 | test_the_numbers_in_the_readme; pressed in a browser
- "Late requests fall to 5 of 320, and neither change is enough alone." | tests/test_rules.py:197 | same test and test_the_sample_needs_two_teams_and_neither_change_is_enough_alone
- "With the smaller model and a 2.75 s timeout the 8 s promise holds, and the plan is still refused." | tests/test_api.py:28 | test_the_fast_plan_with_the_unproven_model_is_refused
- "With fewer than 59 requests, a 95% promise is not called proven." | src/budgetdesk/rules.py:29 | by hand 0.95^58 = 0.051 and 0.95^59 = 0.048; test_how_many_late_requests_still_prove_the_promise and test_too_few_requests_never_prove_a_promise
- "Code rejects it if a figure is not in the replay, a team is missing or the decision is wrong." | src/budgetdesk/record.py:50 | test_a_note_that_does_not_is_replaced and test_a_note_must_state_the_decision_and_not_its_opposite; a stand-in model with a false figure, pressed in a browser
- "Limit: a silent model costs up to 25 seconds first." | src/budgetdesk/record.py:99 | a stand-in model that slept 40 s: the note by rules came after 25.5 s
- "With no change the replay returns the recorded times." | src/budgetdesk/replay.py:40 | test_no_change_replays_every_request_to_the_recorded_time
- "A failed call stays failed under another model." | src/budgetdesk/replay.py:67 | test_another_model_does_not_rescue_a_failed_call
- "Up to 5 MB, 20,000 spans and 600 calls per request." | src/budgetdesk/traces.py:6 | test_wrong_input_gets_422_and_a_sentence and test_a_request_with_thousands_of_calls_is_left_out; six 4 MB files at once in 256 MB
- "It stops after 160 plans or 15 seconds, and says so." | src/budgetdesk/rules.py:450 | test_a_search_cut_short_says_so; the sample needs 21 plans
- "the server keeps no plan and no trace." | src/budgetdesk/main.py:105 | test_two_visitors_with_different_plans_do_not_see_each_other; container restarted between two requests
