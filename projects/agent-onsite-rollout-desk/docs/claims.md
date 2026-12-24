# Claims

- "Code picks each step." | src/rollout/agent.py:95 | tests/test_rollout.py wrong model proposal: the run still succeeds
- "The customer update is checked." | src/rollout/doctor.py:30 | tests/test_rollout.py update check; read the check: spelled numbers are not matched
- "Not knowing is an answer." | src/rollout/doctor.py:42 | broke the ticket system on the local page: no rule, escalation
- "Rights come from the token." | src/rollout/agent.py:105 | tests/test_rollout.py token checks
- "Injects one of eight faults and reruns" | src/rollout/sites.py:57 | counted the faults in the second list
- "Break something" | src/rollout/sites.py:57 | local page walk

## Not run
- The model on: no gateway here, so the model steps were run with a fake reply in the tests. Docker image build not run.
- The hosted demo answers 502: taken down 2026-12-20 (scripts/not-live-demos.txt). The Try it steps were walked on a local run.

## Pictures
- pending

## Unsure
- none
