# Claims

- "The model proposes and code checks the proposal." | src/automate/builder.py:129 | pytest (8 passed); live "Failed payment": model draft rejected with the reason shown
- "A model draft must pass a check of its trigger, condition fields and action types against the list in `catalog.py`." | src/automate/catalog.py:32 | pytest test_bad_model_draft_is_rejected
- "You see the effect first." | src/automate/engine.py:240 | live: "on a sample month of 200 events this rule fires 16 times"
- "Each drafted rule is replayed on 200 made-up events, with counts of firings, actions and approvals." | src/automate/api.py:54 | live: draft of the two examples showed the three counts
- "A repeated event or step does not send twice." | src/automate/engine.py:96 | live: duplicate and crash scenarios showed 3 actions performed
- "A card charge and a chart note wait for a person." | src/automate/catalog.py:25 | live "Failed payment": held, then Approve; "Run the checks" 15 of 15
- "The engine holds these two actions until **Approve** is pressed." | src/automate/engine.py:112 | same run
- "Retries: each time a step is run it gets up to four attempts, and **Retry** starts a new count." | src/automate/engine.py:9 | live outage log "try 4 of 4"
- "State: at most 200 run sessions are kept in memory and are lost on restart." | src/automate/api.py:16 | read the code

## Not run

- None of the Try it steps. All were run on the live address on 2026-12-25.

## Pictures

pending

## Unsure

none
