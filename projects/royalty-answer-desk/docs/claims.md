# What backs the README

Each line: the sentence, where the code is, what was run.

- "Money is worked out in SQL and code." | src/royaltydesk/tools.py:23 | pytest (7 passed, PostgreSQL 16); browser walk with no model gives the same figures
- "A draft is checked before it is shown." | src/royaltydesk/llm.py:29 | drafts with a new number, no artist or no asked figure: rejected; a draft with gross and payable swapped passed, so the limit is stated
- "Text in a contract is treated as data." | src/royaltydesk/agent.py:145 | browser walk with the side letter; pytest test_instructions_inside_a_document_never_reach_the_model; a reworded order was not flagged, so the limit is stated
- "A person approves each payment." | src/royaltydesk/api.py:75 | proposed a payment for the artist on hold: 409; the same payment twice: 409
- "A proposed change is tested against known answers." | src/royaltydesk/evals.py:27 | browser walk of the three changes: 12, 9 and 9 of 12 passed
- "You see USD 5,919.03, the **Figures** behind it and the **Contract clauses used**." | src/royaltydesk/tools.py:23 | browser walk after Reset sample data

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.
- A real language model: the browser walk used the answers written by code. The draft check was tried with drafts passed in directly.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
