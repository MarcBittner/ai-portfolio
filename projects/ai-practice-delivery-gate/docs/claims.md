# Claims

- "**Rules find the problems.** Six written rules decide what is wrong." | src/practicegate/engine.py:30 | `python -m practicegate.evaluate`: fixes 10/10, rules all pass
- "**Apply needs an approval first.** A fix that was not approved is refused." | src/practicegate/session.py:63 | local app: Apply before Approve was refused
- "**One change is blocked here.** An autonomy change on a deployment that touches finance data cannot be approved in this app." | src/practicegate/session.py:47 | local app: invoice-matching agent card blocked
- "**Model text gets a simple check.** A reply with a run of digits that is not in the facts is replaced by a template." | src/practicegate/llm.py:41 | `pytest -q`: 19 passed
- "**Priority:** severity times ten, plus one for each missing control on an access or audit finding." | src/practicegate/engine.py:213 | local app: priorities 30, 21, 20, 10

## Not run
- No live demo: the address answers 404, so Try it was walked on a local run.

## Pictures
- pending, added by the picture script

## Unsure
- none
