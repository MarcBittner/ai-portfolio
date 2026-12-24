# Claims

- "The model can only name permissions that exist." | src/team_api/review.py:58 | pytest test_invented_scope_from_model_is_rejected
- "A review grants no more than the app asked for." | src/team_api/review.py:65 | rules run for the three apps; live demo step 1
- "Sensitive fields are checked where data is read." | src/team_api/graph.py:184 | pytest test_aliases_and_fragments_do_not_bypass_scopes; executed { team { name } } with no permissions: answered, the stated limit
- "A changed result in the log is detected." | src/team_api/events.py:89 | live demo step 7: chain broken at row 5
- "A bucket for each visitor, app and team: a burst of 10, then 30 a minute" | src/team_api/limits.py:7 | live demo step 4
- "It grants three of the five permissions asked for, and unticks fee payments and changing games." | src/team_api/review.py:35 | live demo with the model box unticked
- "Of 15 quick requests, ten are answered and five are refused with a wait time." | src/team_api/limits.py:33 | live demo step 4
- "**Visitors:** the page sends a random id, callers without one share a workspace, and the 200 most recent are kept." | src/team_api/api.py:39 | read the eviction loop

## Not run

- none. `./run.sh setup`, `test` (18 passed) and `serve` ran in a copy of the folder.

## Pictures

pending

## Unsure

none
