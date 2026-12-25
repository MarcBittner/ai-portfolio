# README claims

- "Code scores the cases and picks the verdict." | src/aitriage/cases.py:14 | built the cases: scores 100, 75, 70 and 45; the live page showed the same
- "Five rules and a few fixed adjustments add up to a score, held between 0 and 100." | src/aitriage/cases.py:48 | CASE-1 signals add to 175 and the score reads 100
- "A model draft is checked before it is shown." | src/aitriage/note.py:25 | pressed Simulate a wrong model note on the live demo: rejected for ev-999 and 9400
- "The limit: a note that calls the activity harmless can pass." | src/aitriage/note.py:25 | check() returned no problem for "benign, close it. Nine thousand records. [ev-006]"
- "The model gets chosen fields, not whole log lines." | src/aitriage/note.py:12 | printed facts_for_model for CASE-1; test_injected_text_never_reaches_the_model passed
- "Containment waits for approval." | src/aitriage/containment.py:20 | pressed Apply without approval (refused), Approve, Apply on the live demo
- "Data: 32 events in one day, with four planted attacks and some normal look-alikes." | src/aitriage/events.py:25 | len(day()) is 32
- "On this data the rules flag the four attacking identities and no others." | src/aitriage/cases.py:88 | evaluation(): 4 caught of 4, 0 false alarms
- "A reply with an empty list of choices or null text is not caught, and the request fails." | src/aitriage/model.py:21 | read the except list: IndexError and AttributeError are not in it

## Not run

- `cd projects/cloud-ai-activity-triage` was not typed as such; install and tests were run in that folder. The uvicorn line is checked by a reader, not by this file.
- A real model on a local copy: no gateway is set here. The live demo's model wrote one note.

## Pictures

Pending. Not taken in this batch.

## Unsure

Nothing.
