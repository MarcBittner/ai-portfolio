# Claims

- "The verdict comes from rules and data." | src/workjudge/judge.py:76 | pytest passed; no model call in the code
- "A static filter runs before the code does." | src/workjudge/judge.py:23 | live page: environment loader gave blocked (never executed)
- "A security failure is not retried." | src/workjudge/harness.py:166 | live page: tenant leak shows one attempt
- "A protected file waits for a person." | src/workjudge/harness.py:13 | live page: rounding policy run held for a person
- "Replaying a built-in batch adds nothing." | src/workjudge/ledger.py:57 | live page: replay added 0, skipped 50
- "All companies and figures are invented." | src/workjudge/ledger.py:27 | read the generator
- "Code over 8,000 characters is not run." | src/workjudge/judge.py:16 | read MAX_CODE and the length check
- "**Speed check:** a rollup of 4,000 entries is timed, and over 350 ms fails." | src/workjudge/judge.py:15 | live page: Correct but too slow rejected at 1689 ms, clean at 5 ms

## Not run

Commands are run in a copy of the folder.

## Pictures

Pending; a script adds them.

## Unsure

None.
