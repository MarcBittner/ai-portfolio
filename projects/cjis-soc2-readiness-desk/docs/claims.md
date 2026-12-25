# Claims

- "The four cards show 4 of 16 controls ready." | src/readydesk/engine.py:61 | live app, first load
- "The first card moves to 6 of 16." | src/readydesk/engine.py:61 | live app after the two buttons
- "The prompt's facts come from the linked controls." | src/readydesk/drafts.py:98 | read draft()
- "A draft has to cite evidence from the request." | src/readydesk/drafts.py:66 | live app: R4 draft rejected for E09, E10
- "A gap has to read as a gap." | src/readydesk/drafts.py:78 | tests; "has no problem and is encrypted" passed this rule
- "Numbers are compared with the facts." | src/readydesk/drafts.py:83 | problems(): "202" passed for a ready control whose fact holds a 2026 date; a word number passed
- "Rules write the answer when the model cannot." | src/readydesk/drafts.py:106 | run locally with no gateway; read llm.py
- "The server keeps 300 visitor copies and caps draft requests that use the model at 20 for each." | src/readydesk/api.py:15 | read

## Not run

- The Dockerfile was not built.
- The run commands were run in a copy of the folder on Python 3.13, not on 3.11.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
