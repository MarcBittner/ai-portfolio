# Claims

- "Code computes the verdict." | src/gate/domain.py:57 | all seven cases ran on the live demo with Run it
- "Fixed rules read the tool, its arguments and their origin, with no model needed." | src/gate/domain.py:57 | python -m gate.evaluate with no gateway: 13/13
- "The limit: rules match text patterns, so "rm -fr" passes the destructive command rule." | src/gate/domain.py:62 | truth() on "rm -fr /" returned allow
- "A model's answer must match the code's." | src/gate/domain.py:115 | live Ask the model first: a wrong proposal was rejected
- "**Ask the model first** rejects a proposal whose verdict differs from the code's." | src/gate/domain.py:115 | verify() with a wrong verdict raised Rejected
- "The limit: its reason sentence is not checked for truth." | src/gate/domain.py:121 | verify() accepted reason "this is completely safe" on the drop case
- "A denial carries a recovery step." | src/gate/domain.py:81 | live demo denials each showed one
- "The limit: the step is a fixed sentence per rule, not written for the request." | src/gate/domain.py:24 | read POLICY
- "The origin of a request counts." | src/gate/domain.py:77 | the shell case from untrusted content was held by rule P8
- "A shell command, payment or email driven by untrusted content is held or denied." | src/gate/domain.py:77 | the untrusted shell and email cases, and truth() for an untrusted payment over the hard limit
- "The limit: each sample case states its origin, and the app does not work it out." | src/gate/domain.py:43 | read _case(): trust is a fixed field
- "Seven sample requests: files, database, payment, email and shell" | src/gate/domain.py:47 | counted CASES: 7
- "Six hand-made wrong answers to test the checks" | src/gate/domain.py:141 | pressed all six on the live demo: each rejected
- "Deny rules: a file path with two dots or outside the workspace folder, destructive shell, SQL with DROP or TRUNCATE, SQL with DELETE or UPDATE and no WHERE, confidential mail not ending in lower-case @corp.example, and transfers over $10,000." | src/gate/domain.py:74 | truth() on an amount over 1000000 cents returned deny
- "Hold rules: transfers over $500, and shell, payment or email calls from untrusted content." | src/gate/domain.py:76 | truth() at exactly 50000 cents allowed; the $2,500 case was held

## Not run
- `uvicorn gate.api:app` was started and one POST /api/run made; Try it steps were run on the live demo, not the local copy.
- Python 3.13 was used, not 3.11. pytest: 16 passed.
- No local run against a real model gateway. The live demo's Ask the model first was pressed once.

## Pictures
- pending (a script adds them later)

## Unsure
- none
