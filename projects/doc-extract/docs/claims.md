# Claims

- "Picks one of three field lists, the model provider and whether a model may fill gaps" | src/doc_extract/schemas.py:29 | live page: invoice, resume, contact
- "The model only fills gaps." | src/doc_extract/api.py:79 | read; ./run.sh test: 46 passed, 7 skipped
- "Each value names its method." | src/doc_extract/extract.py:107 | live page: label, pattern, llm rows
- "Typed values get a format check." | src/doc_extract/extract.py:55 | TestClient: euro amount with comma decimal marked valid as 1.23
- "A model value is highlighted only if found." | src/doc_extract/llm_extract.py:31 | TestClient: supplied total not in the text listed with no span
- "Size:" | src/doc_extract/models.py:16 | read: max_length=100_000
- "Money: some amounts are misread and still marked valid, such as $1284.50 read as $128." | src/doc_extract/extract.py:27 | second reader ran it

## Not run

- The Docker image was not built. No keyed provider or local Ollama was tried.

## Pictures

- docs/main.webp: pending
- docs/after.webp: pending

## Unsure

- Nothing.
