# README claims

- "Code finds the problems and the model words them." | src/csar/engine.py:175 | read check(); the model is only called by explain
- "The limit: the rules see only the fields in each row." | src/csar/engine.py:175 | read check()
- "Apply is refused without approval." | src/csar/session.py:63 | pressed Apply first on the live demo: approval required
- "The limit: there is no sign-in, so the approver name is not verified." | src/csar/api.py:111 | approved on the live demo as a made-up name
- "A fix is checked before it is applied." | src/csar/session.py:63 | read apply(); tests passed
- "The limit: the change edits the rows here, not a real cloud account." | src/csar/engine.py:248 | read apply_fix()
- "A rule passes at an F1 of 0.95 or more, and the run also needs every sample fix to clear its finding." | src/csar/evaluate.py:44 | live Eval tab: 14 of 14, passing

- "The limit: a number in words passes, and so does a new decimal built from known digits." | src/csar/llm.py:41 | grounded() accepted nine million, and 60.15 against facts 60 and 15
- "Two kinds of fix are blocked from approval." | src/csar/session.py:47 | live demo edge cases: both cards show Blocked

- "A reply that fails the digit check is replaced by a template." | src/csar/llm.py:41 | grounded() returned false for a reply with a new figure
- "The check compares runs of digits in the reply with the facts it was given, and drops a long reply too." | src/csar/llm.py:41 | read grounded(); limit is 600 characters
- "The limit: rows are assumed to have different names, and applying the cost fix first can bring a service under the line." | src/csar/session.py:36 | two rows of one name: one approval marked both; cost fix unblocked a zone fix

## Not run

- A forced bad model reply on the live demo: the number check was tried by direct calls.
- `docker build`.

## Pictures

Pending. Not taken in this batch.

## Unsure

Nothing.
