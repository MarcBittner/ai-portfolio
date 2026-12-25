# Claims

- "A grader is tested with wrong answers as well as right ones." | src/taskbench/catalog.py:47 | pytest 22 passed; a no-cache answer reading store.rows was accepted by the hardened verifier, stated as the limit
- "The speed task counts work as well as keeping a time limit." | src/taskbench/verifiers.py:114 | a quadratic answer using str(ref) was accepted, stated as the limit
- "A verdict has to repeat." | src/taskbench/engine.py:14 | live page: "same result on 3 runs"
- "A draft statement that allows two behaviours is flagged." | src/taskbench/engine.py:86 | live page step 4: disagree on 41 of 60 inputs
- "One server process does at most two runs at once." | src/taskbench/engine.py:15 | read the semaphore
- "The verdict is \"Do not submit\": two wrong answers are accepted." | src/taskbench/catalog.py:52 | live page step 1

## Not run

- Run it was run in a copy of the folder with Python 3.13 on Linux (22 tests passed, audit exit 0), not 3.11. The Try it steps were walked on the live address.

## Pictures

Pending.

## Unsure

Nothing.
