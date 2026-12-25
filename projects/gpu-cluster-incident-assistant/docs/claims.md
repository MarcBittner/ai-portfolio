# Claims

- "Findings come from parsing rules." | src/gpu_incident/analyse.py:162 | analysed all seven incidents with no model
- "A model rewrite is checked before it is shown." | src/gpu_incident/drafts.py:121 | stubbed replies: "99" rejected; "The provider is not at fault" and "fifty thousand" passed
- "Changes above a quarter of the cluster are blocked." | src/gpu_incident/actions.py:17 | approving the leaf reboot returned 409
- "Apply needs an approval first." | src/gpu_incident/actions.py:132 | apply before approve 409; approve, apply, approve, apply all 200
- "The eval runs on generated incidents." | src/gpu_incident/evaluate.py:23 | python -m gpu_incident.evaluate: 70 cases, PASS
- "The rolling reboot of a switch's eight nodes is marked blocked, at 50% of the cluster." | src/gpu_incident/actions.py:63 | read in the page
- "Press Audit to see those events, then Eval for scores on 70 generated cases." | src/gpu_incident/evaluate.py:56 | pressed both: 70 cases
- "Seven sample incidents, each with a verdict and its raw logs" | src/gpu_incident/fixtures.py:14 | counted KINDS
- "Seven kinds of incident run with ten seeds each." | src/gpu_incident/evaluate.py:15 | read SEEDS
- "With the variable set and `PREWARM` left at 1, the app also asks for the seven sample rewrites at start." | src/gpu_incident/api.py:29 | read lifespan and _prewarm

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local run.
- A real model gateway: rewrites were tested with a stubbed reply.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
