# Claims

- "**The decision is code.** A model only helps pick a sentence when several could state a fact, and writes the note." | src/intake/desk.py:74 | live: decisions shown with picks by code and by model
- "**A pick has to be relevant.** A model pick counts only if code already found that sentence relevant to the fact, and code reads the value from it." | src/intake/extract.py:98 | `pytest -q`: 27 passed
- "**Contradictions stop approval.** When the training or retention sentences that code reads give different values, the decision is at best needs info." | src/intake/extract.py:116 | live second request: needs info
- "**Planted instructions are skipped.** A sentence matching a few patterns is left out before code or model reads facts from it." | src/intake/extract.py:90 | live: the planted line was ignored
- "**The note is checked lightly.** Some notes that miss the decision are replaced by a template." | src/intake/desk.py:104 | live note for SlideSmith: template shown for that reason

## Not run
- `./run.sh setup` and `./run.sh serve` were not run here; the tests (27 passed) and the eval (PASS) ran from a copy with the same dependencies.

## Pictures
- pending, added by the picture script

## Unsure
- none
