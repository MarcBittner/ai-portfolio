# Claims

- "Fix commands are shown, never run." | src/burnpager/ops.py:43 | read execute(): it formats the command and reads recorded data
- "The model does not choose the fix." | src/burnpager/api.py:110 | act() takes the cause from rules; injected model answer test passed
- "Its answer is checked." | src/burnpager/investigate.py:48 | test_model_answer_is_checked
- "The check wants a listed cause and evidence numbers such as E1, and shows disagreement." | src/burnpager/investigate.py:59 | tests; live page showed an agreement
- "A log line cannot get a rollback allowed." | src/burnpager/investigate.py:26 | live page refused the rollback; test with an injected model answer passed
- "The sample spike pages nobody." | src/burnpager/slo.py:97 | live page: onboarding reads quiet
- "A page needs both a long and a short time window over the limit, so a short but severe spike would still page." | src/burnpager/slo.py:97 | read evaluate(); tests
- "A quiet result is always labelled a short blip, even for a running fault under a loose objective." | src/burnpager/investigate.py:28 | POST /api/investigate notes-db with objective 0.99 returned transient
- "A runbook paragraph with an unknown figure is dropped." | src/burnpager/ops.py:57 | test_runbook_drops_invented_numbers
- "Allows the one action that matches the cause and refuses the others" | src/burnpager/ops.py:32 | every action tried on every incident and objective
- "page above 14.4 times the budget rate over 1 hour and 5 minutes, or above 6 times over 6 hours and 30 minutes." | src/burnpager/slo.py:16 | read POLICIES
- "Under a 99% target, the meeting notes incident reads quiet while the fault is still running." | src/burnpager/sim.py:44 | POST /api/open with objective 0.99
- "Budget left assumes the earlier part of the 30 days was spent at 20% of the allowed pace." | src/burnpager/slo.py:100 | read evaluate()

## Not run

- The container build and its Prometheus were not built locally. The live address reported Prometheus as its engine.

## Pictures

- Pending, added later by script.

## Unsure

- None.
