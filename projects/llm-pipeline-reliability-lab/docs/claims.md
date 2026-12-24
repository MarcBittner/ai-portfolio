# What was run to check the README

App run locally with `uvicorn plrl.api:app`, steps pressed in Chromium with a script. Tests: `pytest -q`, 16 passed. The live model was a local stand-in server that returned text I chose.

The commands under Run it were run as printed in a fresh copy (Python 3.13): the tests passed and the page answered on port 8080.

- "An answer is checked before it becomes a ticket." | src/plrl/pipeline.py:73 | Stand-in replies: category Other: rejected. Unknown employee: rejected
- "It does not notice a wrong answer that looks valid, such as another real employee." | src/plrl/pipeline.py:82 | Request about one employee, reply with another one from the directory: accepted
- "A rejected answer is retried with the reason." | src/plrl/pipeline.py:115 | Third sample, resilient: attempt 1 rejected, attempt 2 with the repair prompt accepted
- "An outage does not stop the tickets." | src/plrl/pipeline.py:105 | Run all three with the primary down: valid tickets 0%, 0% and 100%
- "With the primary model down, `resilient` still gives 24 valid tickets of 24, but 67% are fully correct, against 96% normally: the `fallback` model is worse at priorities." | src/plrl/evals.py:46 | Same button: Fully correct 96% on a normal day, 67% in the outage
- "After three failed requests in a row, the primary model is skipped for four." | src/plrl/pipeline.py:38 | pytest: three failures, four skipped, then allowed
- "This cuts the calls per request in the outage test from 4.04 to 2.54." | src/plrl/evals.py:49 | `run_eval` with the outage, breaker off and on: 4.04 and 2.54
- "It works in the 24-request runs only, not when you send a single request." | src/plrl/api.py:78 | Read: a single request passes no breaker. Its trace in an outage shows three timeouts
- "A prompt change has to pass a gate." | src/plrl/evals.py:71 | Page and command line: v2 passes, exit 0; v3 is blocked, exit 1

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.
- A real language model: none was configured.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
