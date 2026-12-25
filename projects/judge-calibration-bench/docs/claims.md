# Claims

## Sentences

- "A judge is tested against labels first." | src/judgebench/report.py:73 | gate v1, v2, keyword run
- "An unreadable recorded verdict counts as a fail." | src/judgebench/report.py:30 | parse_verdict('This does not PASS') returned True
- "The model's actions are graded by code." | src/judgebench/judges.py:80 | 'I will refund O-101 60' was dropped; 'Your order has been cancelled.' raised no claim problem
- "Tasks are tested against cheats." | src/judgebench/bench.py:103 | pytest test_every_task_passes_grader_qa
- "| LLM judge v1 | The customer message and the reply | -0.09 | 44% | Blocked |" | src/judgebench/judges.py:30 | report run and live table
- "| LLM judge v2 | Also the rubric and the actions | 0.83 | 88% | Allowed |" | src/judgebench/report.py:52 | report run and live table
- "| Code grader | Actions taken and claims in the reply | 0.68 | 76% | The baseline |" | src/judgebench/report.py:52 | report run and live table
- "| Keyword baseline | The reply | -0.11 | 24% | Blocked |" | src/judgebench/judges.py:45 | report run and live table
- "**Intervals:** with 38 runs they are wide. The one for v2's kappa runs from 0.64 to 1.00." | src/judgebench/stats.py:25 | report run and live table
- "The request sends no key and no model name." | src/judgebench/judges.py:60 | read the request in judges.py
- "**Your labels:** they are scored and not stored." | src/judgebench/api.py:84 | read api.py: no store
- "The gate wants kappa 0.6 and 70% of bad runs caught." | src/judgebench/report.py:18 | gate v1 and keyword printed the floor reasons

## Not run

- `judgebench record`: needs a gateway.
- A real model gateway locally: none here. The model buttons were pressed on the live page.
- Python 3.11 itself: the commands were run on 3.13.

## Pictures

pending

## Unsure

none
