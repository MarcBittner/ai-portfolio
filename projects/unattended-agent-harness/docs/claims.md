# Claims

- "Code decides what happens to a change." | src/harness/pipeline.py:98 | pytest test_outcome on the eight tasks
- "Behaviour checks come after the CI tests." | src/harness/pipeline.py:75 | live metric task: CI passed, behaviour check failed
- "Passing changes to infrastructure or the pipeline go to a person." | src/harness/pipeline.py:13 | live replica task: sent to a person
- "Code is screened, then run in a subprocess." | src/harness/sandbox.py:49 | pytest test_sandbox_refuses
- "One of eight tasks, with a recorded or model-written change" | src/harness/tasks.py:30 | counted TASKS; live model run on the booking task
- "Attempts: up to three with the eval loop on, one with it off." | src/harness/pipeline.py:11 | live hold-time task showed three attempts
- "the same code and tests are not run twice while the result is still cached" | src/harness/pipeline.py:29 | live page showed cached results

## Not run

- None of the Try it steps. All were run on the live address on 2026-12-25.

## Pictures

pending

## Unsure

none
