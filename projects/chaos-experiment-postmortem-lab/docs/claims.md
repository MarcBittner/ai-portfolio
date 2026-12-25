# Claims

- "Losing an optional cache breaks the objective: success falls to 75.7% during the fault." | src/chaoslab/sim.py:144 | live app, pod_kill-session-cache, Run experiment: success 75.7%, hypothesis violated
- "The simulator produces the numbers, not the model." | src/chaoslab/sim.py:88 | ran lab.ranked() with no gateway set: all figures present; narrate only returns text
- "Code works out success rate, p99 latency and error budget from replicas, retries, timeouts and worker limits." | src/chaoslab/sim.py:88 | read solve() and run(); Apply changes replicas or retries and the figures change
- "The model is only asked to phrase facts from that run." | src/chaoslab/llm.py:54 | pointed LLM_GATEWAY_URL at a local fake and read the request: a system prompt and the facts
- "It is a toy model, so the numbers do not predict a real system." | src/chaoslab/sim.py:88 | read the module: six hard-coded services, no measurements
- "A reply is checked against those facts." | src/chaoslab/llm.py:38 | called llm.grounded with good and bad replies
- "Each run of digits in it must appear in the facts, it must pass a blame word list, and it must be 600 characters or fewer." | src/chaoslab/llm.py:38 | grounded() refused a 601 character reply and a new number
- "This does not check meaning: a number written in words passes." | src/chaoslab/llm.py:34 | grounded("success fell to nine percent", "a") returned True
- "A fix is simulated before it is offered." | src/chaoslab/lab.py:46 | read suggest(); live app showed predicted success and p99 beside each fix
- "On a failing run, each built-in fix not yet applied is simulated on top of the applied ones." | src/chaoslab/lab.py:50 | read the loop in suggest(); printed suggestions for all twelve experiments
- "It cannot propose anything outside those four." | src/chaoslab/sim.py:200 | suggest() loops over FIXES only
- "The abort rule stops a bad experiment." | src/chaoslab/sim.py:157 | live app: abort guard fired at minute 12; 3.1% budget with it, 7.61% without
- "In the simulation, the fault is removed after two minutes above a 14.4x burn rate." | src/chaoslab/sim.py:156 | same run
- "The rule watches errors only, so a run that is slow but succeeds runs its full window." | src/chaoslab/sim.py:156 | latency-credential-store-100: hypothesis violated, 0 budget burned, abort minute none

## Not run

- The Dockerfile was not built.
- The run commands were run in a copy of the folder on Python 3.13, not on 3.11.
- A real LLM gateway was not set up locally; the live demo's AI note was pressed once and answered, and a local fake was used for the error case.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
