# Claims checked

- "Code scores, and the model is asked only about unclear alerts." (in a run; an open card may also ask for a comment) | src/mktsec/runner.py:74 | test_run_asks_the_model_about_unclear_alerts_only: three calls in a run of 17
- "From 50 points an alert is an attack, below 30 it is harmless." | src/mktsec/policy.py:5 | A01 by hand 25+35+20+30=110, A06 30+25+20+25=100; test_some_alerts_are_unclear_to_the_code
- "The model can raise an unclear alert, but only a person can close one." | src/mktsec/triage.py:122 | test_only_a_person_can_close_an_unclear_alert; fake gateway answering benign against the container
- "A wrong \"attack\" still starts the planned actions." | src/mktsec/runner.py:107 | test_an_attack_found_by_the_model_still_meets_the_limits
- "An answer must cite a fact that exists." | src/mktsec/triage.py:67 | test_without_a_usable_answer_a_person_decides with invented and nested citations
- "Sentences that match a list of patterns are removed before the model reads them, and add 30 points." | src/mktsec/policy.py:30 | A01 card: only "My seats were wrong." is left; X1 is +30
- "The model picks no action or target." | src/mktsec/triage.py:148 | the plan is read from the alert type; the model's JSON has no action field that is used
- "Code checks scope and a budget of five automatic actions." | src/mktsec/guard.py:30 | four probe buttons; test_two_steps_at_once_never_handle_an_alert_twice
- "An action here calls no outside system: it is a record in memory." | src/mktsec/runner.py:121 | read `_execute`: it appends to a list
- "Seventeen alerts get a verdict one by one. Five actions run by themselves" | src/mktsec/data.py:35 | full run in the container at 1360 and 390 px
- "The app writes nothing to disk." | src/mktsec/runner.py:19 | `docker diff` after full runs in the container: empty
- "At most 300 visitor copies are kept, and one is dropped after two idle hours." (dropped on the next request, not on a timer) | src/mktsec/runner.py:11 | test_desks_are_capped_and_idle_ones_dropped
- "17 sample alerts and 60 generated variants. The scoring code catches 11 of 12 and 35 of 36 attacks, with 0 and 3 false alarms. The one it does not catch in each set goes to a person." | src/mktsec/evaluate.py:27 | `evaluate.run()`: tp 11 and 35, fn 1 and 1, fp 0 and 3, attacks_in_human_queue 1 and 1
