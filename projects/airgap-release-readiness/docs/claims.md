# Claims

Local app in a clean virtual environment, walked with Playwright. `python -m pytest -q`: 7 passed. `python -m airgap.evaluate`: passed. A stub model server was used for the null reply.

- "Open the page. The first site is loaded and the verdict is DO NOT SHIP: 7 of 9 checks fail." | src/airgap/sites.py:4 | Page load showed 7 of 9.
- "Release 2.5.1 supports 16 of 16 combinations." | src/airgap/checks.py:69 | Ran matrix("2.5.1").
- "The verdict is code." | src/airgap/checks.py:61 | Read review(); no model call in it.
- "The matrix uses the same checks." | src/airgap/checks.py:69 | Read matrix().

- "The note gets a digit check." | src/airgap/llm.py:34 | Read grounded(); test_invented_number_is_rejected passed.
- "A reply with a run of digits that the facts lack is dropped, and so is a very long one." | src/airgap/llm.py:34 | Read grounded().
- "An empty name is refused." | src/airgap/api.py:100 | Pressed diagnose with no name: refused.

## Not run
- The live address: this session's network refuses it.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
