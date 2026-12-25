# Claims

- "The matter, people, companies and documents are all invented." | src/matter_retrieval/data/matter.json:1 | written for this demo
- "Permissions are applied before results are returned." | src/matter_retrieval/index.py:97 | asked the Northfield question as three roles; MEM-007 only for the attorney
- "Document text goes through redaction patterns before indexing." | src/matter_retrieval/index.py:62 | redact() on test strings: (555) 123-4567, dotted numbers and "born 01/02/1980" passed through
- "A contract decides what gets in." | src/matter_retrieval/index.py:54 | /api/sources listed BAD-020, BAD-021 and BAD-022 as quarantined
- "A draft is checked against its citations." | src/matter_retrieval/grounding.py:14 | default draft: 2 of 4 flagged; a negated sentence and "fifty percent" passed
- "An edited log entry is detected." | src/matter_retrieval/audit.py:41 | pressed Edit a copy of the first entry: chain broken at entry 1
- "Up to five passages with source, custodian, date, content hash and ranking" | src/matter_retrieval/api.py:78 | five passages shown
- "Five checks, and a table of chunking and retrieval trade-offs" | src/matter_retrieval/evaluate.py:53 | read the gate list
- "Check a draft and press Check draft: two of the four sentences are not supported." | src/matter_retrieval/grounding.py:44 | ran step 5: 2 of 4
- "It scores 18 labelled questions against thresholds in a YAML file, and a test fails when it fails." | tests/test_retrieval.py:53 | counted data/questions.json: 18

## Not run

- The live address: this session's network refuses the host.
- The embedding model: its download host is refused too. Tests (22 passed) and the Try it steps ran locally with a stand-in word-hashing embedder. Step 1 selects keyword search so the ranking does not depend on the model.
- The release gate result with the real model, so the README does not state it.
- `uvicorn` on port 8000 with the real model.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
