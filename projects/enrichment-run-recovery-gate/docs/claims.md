# Claims

- "Choose the case charged twice and press Run it: refund 12 credits." | src/gate/domain.py:44 | pressed Run it on the live page: refund 12
- "Under Bad proposals, press the first button, a retry after the email went out." | src/gate/domain.py:138 | pressed it on the live page: rejected
- "A model proposal must match the action, step, refund and evidence that code derives from the log." | src/gate/domain.py:100 | a live model citing 7 and 8 was rejected
- "Some malformed replies, such as one with no text at all, cause a server error." | src/gate/domain.py:111 | faked an object in evidence: 500; the second reader faked null text: 500
- "After 200 runs, new runs reuse one id, so a decision can land on another visitor's latest run." | src/gate/api.py:60 | ran 205 runs: the next two both got r201
- "Eval: 13 rows, one per case and per bad proposal, with no model call." | src/gate/evaluate.py:12 | ran the eval: 13/13
- "Its summary must be text of at most 300 characters, and what it says is not checked." | src/gate/domain.py:117 | faked a proposal whose summary contradicted the action: accepted

## Not run

- None of the Try it steps were skipped. They were done on the live page. The Run it commands were run in a copy of the folder; the server was checked with curl and then stopped.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
