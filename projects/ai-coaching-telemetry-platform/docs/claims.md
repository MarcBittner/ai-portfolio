# Claims

- "The model suggests, code checks." | src/coachtel/skills.py:68 | pytest passed; live page injected-instruction session: model output had 3 entries dropped or adjusted
- "A new suggestion counts after you accept it." | src/coachtel/store.py:71 | pytest; live page accept and undo
- "Small teams are hidden." | src/coachtel/rollup.py:14 | live page leader view and privacy checks
- "The roll-up reads pseudonymous events." | src/coachtel/rollup.py:20 | live page privacy checks all pass
- "The model gets a scrubbed copy." | src/coachtel/llm.py:19 | read; pytest
- "Your own actions; leaders see counts" | src/coachtel/api.py:159 | live page Audit

## Not run

- None of the five Try it steps: walked on the live address with Chromium on 2026-12-24.

## Pictures

- Pending, a script adds them.

## Unsure

- Nothing.
