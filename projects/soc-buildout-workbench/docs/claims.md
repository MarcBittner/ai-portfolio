# Claims

- "A required field left out, an unknown or doubled raw field, a time that is not a number or a bad IP address gets the built-in mapping instead." | src/pilotdesk/normalize.py:38 | pytest test_wrong_mapping_is_refused and test_mapping_rejects_duplicate_raw_field_and_non_ip passed; live wrong mapping refused "src_ip: raw value is not an IP address"
- "Swapping the process and command line fields still passes." | src/pilotdesk/normalize.py:52 | validate_mapping with process and cmdline swapped returned no problems
- "A model rule must work on the training day." | src/pilotdesk/engine.py:143 | live: a model rule with source "edr|idp|cloud" was refused; pytest test_model_rule_accepted_only_when_it_finds_the_incident passed
- "It must use allowed fields and operators, find a planted attack and raise at most 25 alerts." | src/pilotdesk/engine.py:145 | same test; src/pilotdesk/rules.py:10 has MAX_ALERTS_PER_DAY = 25
- "Rules cannot name the answer key." | src/pilotdesk/rules.py:21 | pytest test_rule_validation_refuses_unknown_field_hidden_columns_and_bounds passed with field _incident
- "An edit is kept only if it raises the F1 score on the training day without losing recall." | src/pilotdesk/rules.py:128 | live and local tune: three templates reached precision 1.0 with recall 1.0
- "It asks for recall of 0.8, precision of 0.7 and at most 10 alerts a day." | src/pilotdesk/engine.py:31 | live scorecard showed the three targets
- "An untuned rule that already meets these also passes." | src/pilotdesk/engine.py:203 | local scorecard on the password spray template before tuning: pass
- "With the template rule the preview is refused: precision on the new day is 0.5." | src/pilotdesk/engine.py:232 | live: "PR refused", precision 0.5, recall 1, 8 alerts
- "Each has three attacks of each kind" | src/pilotdesk/data.py:13 | pytest test_generation_is_reproducible_and_plants_three_incidents_each passed
- "Known fault: a list in place of the technique of a valid model rule, or of a required mapped field, makes the request fail with a server error." | src/pilotdesk/engine.py:137 | model.chat stubbed to return {"technique": [], ...} and {"ts": ["a"]}: TypeError both times

## Not run

- none: `pip install -e ".[dev]"`, `pytest` (24 passed), the evaluation (pass) and uvicorn (health ok) were run in a copy of the folder

## Pictures

pending
