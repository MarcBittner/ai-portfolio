# What was run to check the README

Screens built, app run locally with `python -m traceability`, steps pressed in Chromium with a script. Tests: `pytest -q`, 10 passed; `npm test`, 3 passed. The model was a local stand-in server that returned text I chose.

The commands under Run it were run as printed in a fresh copy (Python 3.13 and Node 22): the tests passed and the page answered on port 8080.

- "The model only words a report." | src/traceability/ai.py:40 | Read: the result is text shown on the page; the draft route writes nothing
- "Without a model it is a fixed template." | src/traceability/ai.py:53 | Called `describe` without a gateway: source "Plain template (no model)", reason "Model unavailable"; no check runs on it
- "It gets the serial number, the step, the measured value, the limits and the badge of the person who recorded it, and returns text." | src/traceability/ai.py:42 | Read the prompt; the badge comes from service.py:67
- "Code looks for the characters of the serial number and three numbers, and refuses words such as rework or scrap." | src/traceability/ai.py:13 | Stand-in replies: a limit left out: rejected. "Rework it": rejected. "BM-01035" for BM-0103: accepted
- "It can miss a wrong number: for 11.2, a draft with 111.2 passed." | src/traceability/ai.py:13 | Stand-in replies with 111.2 and with 11.25: both accepted
- "It does not catch added claims: a draft that also said "57 cells were damaged" passed, so a person has to read it." | src/traceability/ai.py:13 | Stand-in reply with that sentence: accepted
- "Without a model, a template takes over." | src/traceability/ai.py:53 | Page without a gateway: Plain template (no model). Model unavailable.
- "It also covers gateway errors and rejected drafts." | src/traceability/ai.py:51 | Stand-in answering HTTP 500: template, Model unavailable. Draft without 9.5: template, Model draft left out 9.5
- "A gateway reply with `null` as its text is not handled: you get an error, no template." | src/traceability/ai.py:37 | Stand-in reply with `content: null`, posted to /api/ncrs/1/draft: AttributeError, HTTP 500
- "Release is worked out from the records." | src/traceability/rules.py:5 | BM-0103 and BM-0104 list their reasons; pytest releases BM-0102 only after its last step
- "Outdated versions are not checked again after release." | src/traceability/rules.py:17 | Read
- "An edited history record shows." | src/traceability/ledger.py:23 | Verify: all match. Simulate a database edit, verify: record 27 named
- "This covers the history, not the other tables: a torque value changed directly in the steps table went unnoticed." | src/traceability/ledger.py:25 | Set the value to 9.9 in the steps table with SQL: verify still answers ok
- "The same inspector may then not do the final inspection, and the sample has only one inspector." | src/traceability/service.py:62 | Closed NCR-1 as use as is with QA-03, signed step 3, then step 4 as QA-03: refused

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.
- A real language model: none was configured.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
