# Claims

- "A model change needs a known type and some text found in the request." | src/changedesk/intent.py:107 | pytest -q, test_model_cannot_invent_values_or_quotes
- "Isolation is checked on the proposed tenant before anything is applied." | src/changedesk/policy.py:62 | local app, boundary sample blocked on three checks
- "With the rules alone, an unrecognized part sends an unblocked request to a person." | src/changedesk/policy.py:88 | python -m changedesk.evaluate, needs-human 2/2
- "Editing an entry without recomputing its hash breaks the check." | src/changedesk/rollout.py:36 | read only
- "Four sample requests, or your own words for any of six tenants." | src/changedesk/fleet.py:27 | local app
- "Rollout: four simulated stages with a 1% error limit." | src/changedesk/rollout.py:5 | local app, bad rollout sample
- "changes live in memory, up to 300, and are lost on restart." | src/changedesk/api.py:100 | read only

## Not run

The model path was not run: no gateway locally. No live demo exists. Try it steps, tests and the evaluation ran locally.

## Pictures

Pending.

## Unsure

None.
