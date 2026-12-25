# Claims checked for the README

- "Five findings appear, led by a dataset on slow storage that leaves $18,496 a day of processor time idle." | src/storage_advisor/advise.py:135 | live page button 1: five findings, first says $18,496/day
- "The proposed capacity order falls from 130 TB to 80 TB." | src/storage_advisor/advise.py:217 | live page: after wave 1 the order was 130 TB, after the demotion 80 TB
- "Saved checkpoints go from 96 (80.64 TB) to 18 (15.12 TB), with at most 6 hours between them." | src/storage_advisor/sim.py:187 | live page button 4: 96 of 96 and 80.64 TB, recommended 18 and 15.12 TB
- "Code computes the findings, and the model only words the explanation." | src/storage_advisor/advise.py:207 | ran ./run.sh demo with no gateway: all findings printed
- "A model reply with a new figure of two or more digits is replaced by computed text." | src/storage_advisor/explain.py:42 | tests/test_api.py covers a reply with a new number; explain.valid accepts "It saves 64 TB; 9 jobs die"
- "A change that fails a check is refused approval." | src/storage_advisor/api.py:117 | POST /api/approve for the 64 TB move returned blocked
- "The limit: there is no sign-in, and the server runs no safety or approval check on the list of applied changes your page sends." | src/storage_advisor/api.py:75 | POST /api/state with the 64 TB move in applied: flash shown 91.1% full
- "Findings are worked out again after each change." | src/storage_advisor/api.py:100 | live page: applied wave 1, then the demotion, findings changed each time
- "A retention change must keep the last 3 and leave gaps of at most 6 hours." | src/storage_advisor/advise.py:81 | read the code
- "**The forecast:** a straight line through 30 days of flash use." | src/storage_advisor/sim.py:58 | read the code
- "- **Eval:** the seeded cluster plus 60 generated ones." | src/storage_advisor/evaluate.py:118 | ./run.sh eval: 61 cases
- "the seeded cluster plus 60 generated ones." | src/storage_advisor/evaluate.py:118 | ./run.sh eval: 61 cases

## Not run
- ./run.sh serve was not run as printed (it reloads and waits); the same uvicorn command without reload was.
- A model call against a local gateway: none here. Explanations were seen on the live address.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
