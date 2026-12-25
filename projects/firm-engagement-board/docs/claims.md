# Claims in the README

- "A model draft is checked before you see it." | src/firmboard/ai.py:14 | stub drafts: one naming a fee passed, "I attach ..." passed, missing document and "attached" are covered by tests/test_rules.py
- "The screen says who wrote the draft." | web/src/Detail.tsx:66 | pressed the draft button on the live address: source and check line appeared under the text
- "Stage and risk are computed from the work." | src/firmboard/rules.py:19 | live address: Alder moved to In progress after both documents and one task
- "The server holds the task order." | src/firmboard/api.py:79 | POST complete on the third task and on the document task returned "Finish the earlier tasks first" and "Client documents are still missing"
- "The server does not hold the lower bound, and a value such as 0.001 causes an error." | src/firmboard/api.py:17 | POST time with hours 0.001 returned 500

## Not run
- The Docker build (no Docker daemon here). The Run it block was run with PostgreSQL 16 in a copy of the folder, not PostgreSQL 15.

## Pictures
- pending

## Unsure
- none
