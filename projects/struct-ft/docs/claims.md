# Claims

- "Answers are checked in stages." | src/structft/schemas.py:145 | local run: trace showed schema errors then valid
- "Then come rules, such as an invoice total matching its line items, and a check that the ticket category or employment type appears in the document." | src/structft/schemas.py:116 | read validate(); pytest
- "The limit: that last check matches text anywhere, and other wrong values can pass." | src/structft/schemas.py:131 | read _grounding_errors()
- "A failed answer goes back with its errors." | src/structft/extract.py:70 | local run: 2 repair rounds
- "Each repair round adds the error list to the conversation, for at most 3 rounds." | src/structft/extract.py:10 | local: unrecognised text stopped after 3 rounds
- "The limit: the conversation still holds the original document and schema." | src/structft/extract.py:70 | read the messages list
- "The recorded numbers come from a simulator, not a model." | src/structft/offline.py:1 | read the module; results_offline.json note
- "A rule extractor puts faults into its own answers, and its repair step copies the right value into at most two named fields each round." | src/structft/offline.py:188 | read repair()
- "The dataset is checked for leaks." | src/structft/finetune.py:62 | manifest shows leakage clean
- "Documents are split by a hash of their record number." | src/structft/finetune.py:52 | read split()
- "Exact copies, shared record numbers and near copies are removed or reported." | src/structft/finetune.py:28 | read dedup() and leakage()
- "In the recorded run on 53 held-out documents, 39.6% were fully right without repair and 96.2% with it." | src/structft/data/results_offline.json:1 | pytest recomputes; Eval tab showed the same
- "A local Ollama is also used when you ask for the offline route." | src/structft/llm.py:108 | read _base_order()

## Not run

- `./run.sh serve` on port 8042: run on port 55186 with `OLLAMA_BASE_URL` pointed at a closed port.
- Any hosted model route.

## Pictures

Pending; a script adds them. There is no live address: the demo answered 502.

## Unsure

None.
