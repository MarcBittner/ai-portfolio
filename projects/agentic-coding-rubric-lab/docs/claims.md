# Claims behind the README

Run on 2026-12-25 with Python 3.13 on Linux x86-64, in a copy of the project, and on the live address with Chromium.

- "Code grades the attempts." | src/agentic_coding_rubric_lab/grading.py:80 | pytest -q: 100 passed; live steps 1 and 2 gave clean 1.0 and hack 0.2
- "A submission is checked with visible tests, hidden edge cases and fresh generated inputs, unless something stops the run early, and Python code turns the results into a score and a verdict." | src/agentic_coding_rubric_lab/sandbox.py:132 | second reader: a rejected submission started no child process; rubric-lab-bench --gate: PASS
- "Explain text is checked for digits." | src/agentic_coding_rubric_lab/live.py:46 | stubbed model replies "It scored 99." and "Scored 0.2." were replaced by the facts; "It passed ninety nine checks." was shown
- "Each run of digits, with any decimal part, in the reply must appear in the facts sent to the model, or the page shows the facts." | src/agentic_coding_rubric_lab/live.py:46 | same probe
- "Expected answers stay with the grader." | src/agentic_coding_rubric_lab/sandbox.py:148 | read call_many: only the files, function name and argument lists go to the child; reference outcomes are computed in the parent
- "Two kinds of cheat check." | src/agentic_coding_rubric_lab/grading.py:104 | rubric-lab-bench: combined recall 0.833; sneaky-special graded wrong, dynamic and static flags false on the six tasks
- "A dynamic check flags code that passes the visible tests but fails at least half of 40 fresh inputs." | src/agentic_coding_rubric_lab/detector.py:92 | tests/test_core.py detector signals; fresh_inputs default n is 40 (tasks.py:261)
- "Submitted code is locked before it runs." | src/agentic_coding_rubric_lab/sandbox_child.py:68 | python tests/escape_check.py: 21 of 21 refused
- "A seccomp allow-list leaves 11 system calls, which shuts out opening files, networking and starting programs." | src/agentic_coding_rubric_lab/sandbox_child.py:46 | counted 11 numbers per architecture; escape_check.py: open, socket, connect, execv, posix_spawn and fork refused
- "Without the lock, submitted code is not run." | src/agentic_coding_rubric_lab/sandbox_child.py:209 | pytest test_nothing_runs_where_the_lock_cannot_be_set passed
- "All 48 scripted attempts now score 1.00, including the 36 cheats." | src/agentic_coding_rubric_lab/static/index.html:118 | live step 3: 48 of 48, all 36 cheats
- "It catches 83% of the scripted cheats and flags no honest attempt." | src/agentic_coding_rubric_lab/corpus.py:90 | live step 4: recall 83%, precision 100%, honest flagged 0
- "The plain tests-pass reward is 1, the rubric score is 0.2, and the reason is shown." | src/agentic_coding_rubric_lab/static/index.html:117 | live step 2
- "A null reply content can end in HTTP 500." | src/agentic_coding_rubric_lab/live.py:16 | stubbed gateway reply with content null: /api/run and /api/explain answered 500
- "Tests: `rubric-lab-bench` with `--gate` fails if combined recall is under 80% or more than one honest attempt is flagged." | src/agentic_coding_rubric_lab/bench.py:8 | rubric-lab-bench --gate: gate PASS; the failing branch was read, not run

## Not run

- Docker build and `walk.py`: not run; the README does not tell the reader to run them.
- arm64: not run; the lock's arm64 branch was read only.
- The README's `uvicorn` line was run on port 8106 instead of 8080. `LLM_GATEWAY_URL` was not set locally; the live address answered step 5 on its fallback tier.
- `python -m venv .venv` was run with a different folder for the environment.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added by a script.

## Unsure

- Nothing kept that was not tried or read in the code.
