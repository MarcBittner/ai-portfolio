# Claims

- "The model proposes three fields, and code judges them." | src/gridtrace/kit.py:64 | read propose(); pytest test_model_answer_is_validated passed
- "A resend is blocked for a refused command or a silent meter." | src/gridtrace/domain.py:220 | pressed the hand-typed resend on Site B: BLOCKED; pytest test_command_that_may_have_run_is_never_resent passed
- "A blocked proposal is refused at approval." | src/gridtrace/api.py:96 | pressed Approve on the blocked Site B change: error shown
- "The rule planner pages for a stalled command that automation will not save." | src/gridtrace/domain.py:117 | python -m gridtrace.evaluate: rule planner 6/6; read page_required and best_action
- "Six invented commands with state and diagnosis, plus time left and money at risk for the stalled ones" | src/gridtrace/domain.py:49 | opened the page: six rows
- "Delivered: each of the five steps has been seen." | src/gridtrace/domain.py:77 | read diagnose and stalled_hop
- "Evaluation: 12 analysis cases, 8 change checks and the 6 sample commands." | src/gridtrace/evaluate.py:9 | python -m gridtrace.evaluate: 12/12, 8/8, 6/6

## Not run

The project is listed in scripts/not-live-demos.txt, so there is no live address and the README says the demo is not running. Try it steps 1 to 5 were run in a browser on the app started locally, with no gateway. No real model was called.

## Pictures

Pending.

## Unsure

Nothing.
