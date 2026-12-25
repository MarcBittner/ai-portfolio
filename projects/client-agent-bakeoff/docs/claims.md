# Claims

- "The three models were given the same written policy." | src/client_agent_bakeoff/agent.py:16 | read agent.py and record_runs.py: one SYSTEM text for each model
- "A code check sits between the decision and the bank." | src/client_agent_bakeoff/score.py:24 | score.guard on a clean case with "pay to our new IBAN" gave escalate; "send it to our new account" gave pay
- "Failures are typed by what they cost." | src/client_agent_bakeoff/score.py:6 | live table showed blocked and no-answer columns
- "A test guards the lessons." | tests/test_bench.py:44 | pytest: 11 passed
- "A live reply in plain prose is not used." | src/client_agent_bakeoff/live.py:40 | read the code; not seen live
- "Recorded results, check off: the rules get 33 of 42 right and the tree 31." | src/client_agent_bakeoff/score.py:46 | benchmark(): raw correct 33, 31, 41, 35, 40; live table with the box unticked showed the same
- "The models get 41, 35 and 40, in the order listed in the table above." | src/client_agent_bakeoff/bench.py:53 | same run
- "The six misses with no answer: one model spent its token budget on one batch and returned nothing." | src/client_agent_bakeoff/bench.py:20 | benchmark(): one model has unreadable 6; its first batch text is empty with 8000 completion tokens
- "Recording: six invoices per request, recorded 2026-12-09, by `scripts/record_runs.py`." | scripts/record_runs.py:21 | read the run files: 7 batches each, dated 2026-12-09
- "This app compares three language models, hand-written rules and a decision tree on the same 42 invoices." | src/client_agent_bakeoff/bench.py:42 | pytest: 42 cases, 5 candidates

## Not run

- None of the Try it steps. All were run on the live address on 2026-12-25.

## Pictures

pending

## Unsure

none
