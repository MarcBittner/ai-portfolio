# Claims

- "The numbers come from a simulator." | src/gpu_console/sim.py:138 | live: table values with advice; code read
- "The model picks from a short list." | src/gpu_console/advisor.py:128 | code read; eval guard cases 6/6
- "Digits in the explanation are checked." | src/gpu_console/advisor.py:93 | live: guard note replaced an explanation
- "A person applies a change." | src/gpu_console/api.py:165 | local: viewer apply answered 403
- "A digit run whose value is not in the simulated evidence gets the explanation replaced." | src/gpu_console/advisor.py:93 | live guard note; pytest 33 passed
- "Up to three are offered, within a quota of 8 workers." | src/gpu_console/sim.py:9 | code read
- "12 traffic traces and 6 guard cases, run without a model." | src/gpu_console/evaluate.py:14 | python -m gpu_console.evaluate
- "It builds advice on the first 30 minutes of a trace and scores it on the last 30." | src/gpu_console/evaluate.py:37 | code read

## Not run

- Nothing: Try it was pressed on the live page (the Apply button, Undo, probe and Eval included); npm build, pytest (33 passed) and the eval ran locally.

## Pictures

- pending

## Unsure

- none
