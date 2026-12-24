# Claims

Local app: `uvicorn cellplan.api:app --port 8104`, walked with Playwright. `python -m pytest -q`: 37 passed. No model server was available.

- "Code raises the findings." | src/cellplan/checks.py:45 | Ran all three scenarios; findings appeared with no model set.
- "The model only words a summary or a finding." | src/cellplan/api.py:81 | Read /api/explain; findings come from review() alone.
- "Its reply is dropped if it is long or has a run of digits that the facts lack." | src/cellplan/llm.py:45 | tests/test_llm.py passed.
- "Wrong words with right digits, or numbers spelled out, pass." | src/cellplan/llm.py:45 | Read grounded(): it compares digit runs only.
- "The proposed plan is checked again." | src/cellplan/engine.py:58 | Page showed "0 findings after the proposed fixes".
- "It can be applied only if the checks find nothing in it." | src/cellplan/engine.py:90 | With one cell's traffic at 40, ready was False with BLAST_RADIUS left.
- "Each fix is tried on a copy." | src/cellplan/fixes.py:89 | The five fixes on the release scenario were labelled verified.
- "The page labels it verified only if the finding clears and no new one appears." | src/cellplan/fixes.py:104 | Read verify_each().
- "Apply needs a name and the plan hash." | src/cellplan/engine.py:92 | Button stayed off until name and box; tests cover a blank name and a stale hash.
- "An empty name, one of only spaces, or a stale hash is refused." | src/cellplan/engine.py:94 | tests/test_core.py passed.
- "The hash covers the changes and waves, not cell state or policy." | src/cellplan/engine.py:35 | Changed a cell's traffic from 30 to 29: same hash.
- "Findings block the requested change." | src/cellplan/engine.py:88 | Pressed Apply as requested: BLOCKED with 5 findings.
- "A change with findings is not applied as requested; the request fails instead." | src/cellplan/engine.py:88 | Pressed Apply as requested: BLOCKED. tests/test_api.py passed.

- "The limit is the six rules listed above." | src/cellplan/checks.py:7 | Counted CODES.

## Not run
- The live address: this session's network refuses it.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
