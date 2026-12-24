# Claims checked for README.md

- "It is BLOCKED, with five wrong values listed." | src/intake/extract.py:40 | Pressed the button on localhost
- "It is BLOCKED for five missed fields." | src/intake/extract.py:49 | Pressed the button on localhost: 5 missed
- "Eight sample documents, read by rules or by a model" | src/intake/documents.py:15 | Counted the documents
- "Three proposed changes, each scored against today's reader" | src/intake/extract.py:53 | Counted the buttons
- "Four workflow steps, with and without AI, and a call for each" | src/intake/delivery.py:17 | Pressed Show the scorecard: four rows
- "- **A wrong value counts apart from a blank.**" | src/intake/gate.py:23 | Read judge(); tests
- "A change is blocked if it records more wrong values than today, or its accuracy is lower." | src/intake/gate.py:32 | Read judge()
- "- **A model value needs the labelled line.**" | src/intake/extract.py:83 | Fake gateway proposed the contract price: blocked
- "- **The changes are fixed code.**" | src/intake/extract.py:53 | Read VERSIONS
- "- **Speed alone does not earn a rollout.**" | src/intake/delivery.py:43 | Scorecard on localhost
- "- **A small sample gets no call.**" | src/intake/delivery.py:10 | Review row on localhost: keep measuring
- "A gateway answering HTTP 429 is tried up to four times, 8 seconds apart." | src/intake/llm.py:32 | Read the code
- "eight documents and 18 labelled fields: pay stubs, W-2s, bank statements, an appraisal and a draft." | src/intake/documents.py:15 | Counted 8 and 18
- "Outside the offline tier, a reply with null content makes the request fail." | src/intake/llm.py:36 | Fake gateway sent content null: HTTP 500

## Not run

- Try it on the live address: this session's network refuses it. The steps were run on localhost with no model gateway; the model path was tried with a fake gateway.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
