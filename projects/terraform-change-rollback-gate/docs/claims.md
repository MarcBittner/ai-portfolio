# Claims checked

- "A blocked plan is refused approval." | src/rollgate/api.py:81 | test_blocked_plan_cannot_be_approved passed
- "Approval asks for each listed condition." | src/rollgate/api.py:80 | pressed "Approve apply": refusal listed both conditions; approved after ticking and naming
- "The server refuses a drill for a plan with no rollback." | src/rollgate/api.py:71 | test_no_drill_when_there_is_no_rollback passed
- "Compares the gate with a block-on-delete rule on nine cases" | src/rollgate/evaluate.py:8 | "Run the labelled cases": 9 of 9 and 2 of 9

## Not run

- Try it on the live address: the network of this session refuses the host. All steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
