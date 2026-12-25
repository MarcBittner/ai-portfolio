# Claims

- "Capacity, commitments, deadline misses and the hiring verdict are plain functions." | src/rcn/engine.py:45 | /api/plan on the local page; no model call
- "A reply must begin with the requester's function name, contain a phrase such as \"next quarter\" or \"deferred\", and pass a check of its digits against the facts." | src/rcn/draft.py:63 | verify_reply: "forty weeks" and "ships in March" passed; selftest guard cases reject a wrong requester and 40
- "Words such as \"guarantee\" reject a draft." | src/rcn/draft.py:3 | guard case "reply: promises a date" rejected
- "When a hire is recommended, the note must mention that team's name, and some \"no hire\" wordings reject it." | src/rcn/draft.py:91 | verify_board on "We will not hire. All is fine." rejected
- "The rules were written against one set of requests, so the app also shows their score on a separate set, where they do worse." | src/rcn/engine.py:165 | Check the checks: 13/14 team against 3/6
- "Connectors holds 15 weeks for reliability." | src/rcn/engine.py:33 | local page
- "a 30% hold on the rest when the error budget is overspent." | src/rcn/library.py:5 | SLO_FREEZE_SHARE
- "at most one team per quarter." | src/rcn/engine.py:108 | read hiring()
- "a request is committed if it finishes within 13 weeks." | src/rcn/engine.py:66 | read plan()
- "Needs Python 3.11 or newer. Run from this folder." | pyproject.toml:11 | ran install, tests and server in a copy

## Not run

- The live demo is switched off; Try it steps were run on a local copy.
- Model steps were not run: no gateway on this machine.

## Pictures

- pending (no live address; someone has to take them from a local run)

## Unsure

- None.
