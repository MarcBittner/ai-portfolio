# Claims

- "**Code gives the verdict, not the model.** Tests run on the patched files, a small lint checks patched Python source, and fixed rules reject a patch that edits the tests or a file outside the ticket." | src/factory/worktree.py:93 | ran `python -m factory.evaluate` (GATE PASS) and `--policy lax` (lint_gate 3/4, review gate 3/4)
- "**A retry starts clean.** Each attempt is built from the base files plus that attempt's patches." | src/factory/worktree.py:19 | clicked T1 on the live board; both attempts diff against the base
- "**A journalled side effect is not repeated on resume.** Each patch, pull request, merge and deploy is recorded under a key before its stage is marked done." | src/factory/engine.py:283 | step 4 on the live app: 10 effects, each once
- "**Risky tools wait for a person.** Under the strict policy, a production deploy is held until approved, and a second approval of the same call is refused." | src/factory/engine.py:340 | local run: first decide 200, second 409; lax run of T3 deployed with no approval
- "**Under the strict policy, tool output is scanned.** A few text patterns block a result that tries to steer the agent." | src/factory/guard.py:7 | live T4 blocked under strict; a reworded instruction passed `guard.scan`
- "Five of eight tickets merge, T5 is escalated, T4 is blocked and T3 waits for you." | src/factory/tasks.py:96 | live: 5 / 8 merged, 1 escalated, 1 blocked, 1 held

## Not run
- `pip install -e ".[dev]"` was run on a copy of the folder; the tests (38 passed), the eval and the server ran from that install.

## Pictures
- pending, added by the picture script

## Unsure
- none
