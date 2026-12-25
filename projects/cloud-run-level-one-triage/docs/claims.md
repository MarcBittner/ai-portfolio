# README claims

- "Code decides and the model writes." | src/l1triage/triage.py:104 | read triage(); the model is only called in summary.py
- "The limit: the rules were written for these incident types." | src/l1triage/triage.py:18 | read CAUSES: four causes
- "A page needs a long and a short window over the limit." | src/l1triage/triage.py:111 | the three-minute spike: all rules quiet
- "The limit: windows are measured back from the end of the six hours of data, not from the incident." | src/l1triage/triage.py:52 | read burn()
- "A summary that fails a check is swapped for a template." | src/l1triage/summary.py:64 | test_summary_rejects_invented_numbers_and_wrong_cause passed
- "The limit: the scores are hand-set weights, not probabilities." | src/l1triage/triage.py:92 | read score_causes()
- "The second shows 18 of 18 replays reaching the expected call." | src/l1triage/evaluate.py:16 | ran evaluate.run(): 18 of 18

- "The limit: a number in words passes, so does a cause described in other words." | src/l1triage/summary.py:42 | check() passed drafts with ninety percent and Firestore contention
- "A page or ticket without a proven cause says so." | src/l1triage/triage.py:133 | triaged the mixed incident: cause not proven on the page, route names the commander
- "If none passes, no fix is proposed and the route asks for the incident commander too." | src/l1triage/triage.py:133 | mixed incident: fix None

## Not run

- The live demo: the address answered 502 on 2026-12-25, so Try it was walked on a local copy.
- A real model call: the summary was seen from the template, and the checks were run with stand-in drafts.
- `docker build`.

## Pictures

Pending. Not taken in this batch.

## Unsure

- Whether the live address is up.
