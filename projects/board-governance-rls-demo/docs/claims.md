# Claims checked for board-governance-rls-demo

- "27 access, role, login and log probes with expected and actual results" | src/board_gov/sheet.py:38 | sheet.run(): 27 probes, passed
- "Extraction compared with a hand-written answer key on five meetings" | src/board_gov/evaluate.py:1 | evaluate.run(): passed
- "Code finds the action items, owners, dates and decisions." | src/board_gov/minutes.py:71 | tests passed
- "A model summary is checked before it is shown." | src/board_gov/minutes.py:119 | read analyse()
- "A hidden meeting is reported as not found." | src/board_gov/store.py:185 | live demo probe: HTTP 404
- "every account shares the password shown on the page, and the page hands out the one-time code." | src/board_gov/api.py:120 | live demo sign-in
- "The limit: the rules follow set phrasings and miss others, such as "has taken on" or "Priya Raman, can you"." | src/board_gov/minutes.py:19 | live demo: line 7 missed; pasted "Priya Raman, can you" missed
- "The limit: this demo lists its people and some meeting ids without sign-in, so the probe can use them." | src/board_gov/api.py:79 | read /api/people
- "The limit: the hash has no secret key, and removing the newest entries is not detected." | src/board_gov/store.py:130 | read verify_chain()
- "An action the rules find, dated "by 31 November", makes Generate minutes fail." | src/board_gov/minutes.py:38 | parse_due() raised ValueError
- "data is held in memory under an id kept in your browser, and at most 40 are kept." | src/board_gov/api.py:19 | read
- "1 to 60 lines like Name: text; a line with no colon is skipped." | src/board_gov/api.py:172 | read
- "It needs a tag such as [L5], and a tag in that form must name a real line." | src/board_gov/minutes.py:103 | read check_summary()

## Not run

- ./run.sh pg was not run; no Docker here. ./run.sh commands were not run as written; the same install and pytest passed in a clean copy. The Try it steps were run on the live demo.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
