# Claims

- "Code decides the verdict." | src/dataset_builder/engine.py:42 | grade() runs before any model text; llm rationale only replaces the text when 10 to 400 characters long
- "Two graders show what weak tests miss." | src/dataset_builder/grader.py:77 | benchmark(7) gave naive 0.963 and hardened 0.444
- "The correction is graded before it is marked verified." | src/dataset_builder/grader.py:130 | pytest passed; grade() is run on the reference and its hardened_pass becomes verified
- "Submitted code runs locked down." | src/dataset_builder/_runner.py:58 | pytest: 170 passed, 1 skipped, including the escape and sandbox tests
- "Limits per run: 192 MB of memory and 8 seconds of wall time." | src/dataset_builder/sandbox.py:18 | read WALL_SECONDS and MEMORY_BYTES in _runner.py
- "Needs Python 3.11 or newer on Linux, x86-64 or arm64. Elsewhere submitted code is not run." | src/dataset_builder/_runner.py:59 | read lock_down; only run on Linux x86-64
- "Shows the prompt, the visible examples and the reference solution" | src/dataset_builder/static/index.html:40 | read the page
- "Scripted attempts on nine tasks, both graders side by side" | src/dataset_builder/engine.py:98 | live page benchmark listed 9 tasks and 3 profiles
- "The naive one runs the visible examples." | src/dataset_builder/grader.py:92 | live page step 1
- "Known fault: the Export failures button ends in an error, because some records are larger than the 64 KB request limit of the check it calls." | src/dataset_builder/api.py:16 | live page: POST /api/validate answered 413; locally the rolling-sum record is 1.7 MB

## Not run

- Step 3 on a local server: no gateway here. It was run on the live address, where a small fallback model answered and passed.
- Run it was run in a copy of the folder with Python 3.13, not 3.11.

## Pictures

Pending.

## Unsure

Nothing.
