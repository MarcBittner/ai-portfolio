# Claims in the README

- "6 homeowners said yes, and there is no visit for them." | tests/test_core.py:339 | `test_text_all_leaves_homeowners_without_a_visit`, and pressed in Chromium
- "4 are booked, and one who smells gas goes to a person at once." | tests/test_server.py:70 | `test_a_week_without_a_model`, and pressed in Chromium
- "The week is full after 33 texts, and nobody was turned away." | tests/test_core.py:344 | `test_three_waves_fill_the_board_and_turn_nobody_away`
- "Quinn Hale has a new time." | tests/test_core.py:167 | `test_a_homeowner_whose_technician_is_out_gets_new_times_first`, and pressed in Chromium
- "In 2,000 simulated weeks of three rounds, 18% had more yes than visits." | tests/test_core.py:200 | `pytest -rP -k weeks_of_waves` prints 0.184 for the heating board, true shares drawn from the past answers
- "If the quote is not in the message, or rules and model read different days, the agent asks again." | src/openvisits/reading.py:125 | `test_the_model_may_read_more_but_must_quote_the_time`
- "It is not taken for a STOP." | src/openvisits/reading.py:12 | `test_rules_read`, and pressed in Chromium
- "it gets an id and the message, no name." | src/openvisits/agent.py:50 | `test_the_model_reads_and_the_code_checks` looks at the request
- "A heating and plumbing company has seven open visits and 118 customers who are due." | tests/test_core.py:194 | `test_sample_numbers_of_the_first_screen`: 5 + 2 visits to fill, 80 + 38 due
- "Danger, money and STOP are never left to the model." | src/openvisits/reading.py:103 | `test_the_model_cannot_overrule_the_careful_cases`
- "A visit is booked when the homeowner names an open time, takes an offered one or says that any time works." | tests/test_core.py:250 | `test_a_time_the_homeowner_refuses_is_not_booked`, `test_yes_to_a_single_offer_books_it` and `test_typing_an_offered_time_back_books_it`
