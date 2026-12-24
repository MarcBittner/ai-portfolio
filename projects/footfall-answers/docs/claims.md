# Claims behind the README

Numbers not found literally in the code, tests or data:

- 22.9 | src/footfall/tools.py visit_change on the fixed seed in data.py: Northgate 3,984 to 3,072; read from the running app

Counted in the code: 13 questions are `CASES` in src/footfall/evals.py; 5 of them fail with `privacy` off, seen in the running app; eight stores are in `WORKSPACES`; four lookups are in `TOOLS`; five sample questions are in `SAMPLES`.

## Corrected sentences

- "checks the figures in it against the data before you read it" | src/footfall/agent.py:164 | same check as the next line
- "Direction, reasons, number words and some small numbers, such as zero, are not checked" | src/footfall/guard.py:82-92 | ran the check on drafts for a store that fell 22.9%: "is up 22.9%", "doubled", "fell by a third" and "fell by 0%" passed, "fell 31%" was dropped
- "It refuses, because the question is about people." | src/footfall/guard.py:54 | pressed it on the live address
- "with switches for three protections" | web/src/App.tsx, `GUARDS` | read in the code and on the live page
- "code runs them, and it words the answer from the results" | src/footfall/agent.py:161-162 | read in the code
- "A word list refuses questions such as "who visited" before a model is called. Some questions about one person get past it." | src/footfall/guard.py:6-58 | on the live address "Tell me about J. Smith at Elm Street" reached the model; its draft was then dropped for the word "smith"
- "A draft with "she" or "the man", or an uncommon word of the question that no lookup returned, is replaced. An invented name gets through." | src/footfall/guard.py:66-75 | the J. Smith question above, and `test_draft_about_a_person_never_reaches_the_reader`
- "a lookup cannot reach another customer's store" (kept) | src/footfall/tools.py | asked for Cedar Market and Hilltop as the coffee chain on the live address, by question and at `/mcp`, in other letter case and with SQL in the name; all refused
- "A test switches off the number check, note filter and privacy refusal in turn" | tests/test_footfall.py:14 | ran the tests; the live evals were also blocked with each one off
- "The 50 visitor rule and the customer limit have no switch." | src/footfall/api.py, `Settings` | read in the code
- "python3 -m venv .venv" | Run it | `pip install` alone failed with "externally-managed-environment"; with these two lines the install and pytest passed on Python 3.12

## Not run

Every Try it step was done on the live address, and every command under Run it was run, on Python 3.12 and Node 20 (not Node 22).

- The wording of model answers changes between runs. The steps promise only what the code fixes.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 1, after.webp after step 5.

## Unsure

Nothing.
