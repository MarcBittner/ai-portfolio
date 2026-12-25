# Claims

- "**Code works out the answer itself.**" | src/gate/domain.py:37 | ran all four cases on the live page: sev1, sev2, sev3, sev2 with the matching actions and pages
- "**A model proposal has to match all four values.**" | src/gate/domain.py:69 | live Ask the model first: a sev2 proposal for the auth case was rejected; faked matching reply was used, and one with a false summary too
- "**Code writes the plan steps.**" | src/gate/domain.py:87 | faked a reply with an extra first_step key: the plan did not include it
- "**Wrong plans are tried against the same check.**" | src/gate/domain.py:99 | live eval panel 9/9; pressed a bad proposal and got REJECTED
- "**Opening the incident is simulated.**" | src/gate/api.py:102 | approved on the live page: an audit line only
- "The limit: there is no sign-in, and after the first 200 runs, new runs get the same id, so a decision can land on another visitor's run." | src/gate/api.py:64 | a second reader ran over 200 runs locally and saw every later run get the same id
- "Four prepared incidents to choose from" | src/gate/domain.py:28 | the live page lists four cases
- "Five wrong plans you can throw at the checks" | src/gate/domain.py:99 | the live page lists five buttons
- "Runs the four cases and five bad plans through the checks" | src/gate/evaluate.py:15 | live eval: 9 rows

## Not run

- Nothing under Try it: the steps were run on the live address in Chromium.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
