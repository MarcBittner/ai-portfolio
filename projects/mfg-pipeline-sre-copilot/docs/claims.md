# Claims checked for the README

- "Code finds the cause." | src/kubeops/analyze.py:63 | ./run.sh eval GATE PASS; ./run.sh test 32 passed (tie and quiet cases); live Analyze (deterministic)
- "A change is blamed only when three things agree." | src/kubeops/analyze.py:79 | live change table on the memory-limit incident: e1 wrong kind, e2 other cluster, e3 blamed
- "A summary must cite evidence that exists." | src/kubeops/llm.py:22 | tests/test_core.py invented citation case passes; live narration accepted with all ids present
- "Commands pass a gate and are not run." | src/kubeops/actions.py:47 | local POST /api/approve: kubectl delete namespace prod blocked; live Approve (dry run) result dry run ok
- "Some secrets are masked before display and before the model." | src/kubeops/redact.py:4 | live evidence e7 shows redacted email and token
- "page when the error budget burns at 14.4 times the normal rate" | src/kubeops/analyze.py:34 | live alert card: burn above the rule, PAGE

## Not run
- serve with a gateway set: none available here; the live demo was used for the model step.
- Try it step 5 was checked through ./run.sh test and eval, not clicked.

## Pictures
- pending

## Unsure
- none
