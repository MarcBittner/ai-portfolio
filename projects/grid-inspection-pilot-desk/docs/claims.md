# Claims

- "The model only writes two kinds of text." | src/pilotdesk/api.py:126 | read api.py: narrate is called by the memo and ask routes only
- "A draft is checked before it is shown." | src/pilotdesk/narrate.py:47 | read check(); pytest passed (30 tests)
- "A question that matches the table too weakly is declined with no model call." | src/pilotdesk/api.py:158 | asked What does the contract cost?: declined
- "The limit: an unrelated question with the right words is still answered, such as one about promising delivery in two weeks." | src/pilotdesk/evaluate.py:36 | ./run.sh eval lists it as a miss
- "An order without a tick is not sent." | src/pilotdesk/workorders.py:81 | ticked two orders: the other ten said not sent
- "One proposed order per asset, showing up to 12, with delivery results" | src/pilotdesk/api.py:135 | pressed Propose work orders: 37 orders, 12 shown
- "Samples: two seeded sets of 240 images each, with invented asset registers." | src/pilotdesk/data.py:25 | read DATASETS
- "Delivery: orders are signed with HMAC-SHA256 and tried up to 3 times." | src/pilotdesk/workorders.py:15 | pressed Send approved with the first send failing: 503 then 201
- "The receiver is rebuilt on each press, so duplicates are caught only within one press." | src/pilotdesk/api.py:145 | read deliver()
- "Evaluation: 28 questions and 64 delivery checks." | src/pilotdesk/evaluate.py:14 | ./run.sh eval: 64/64

## Not run

The project is listed in scripts/not-live-demos.txt, so there is no live address and the README says the demo is not running. Try it steps 1 to 5 were run in a browser on the app started locally, with no gateway. No real model was called.

## Pictures

Pending.

## Unsure

Nothing.
