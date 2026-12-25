# Claims

- "**Code decides what is wrong.**" | src/pavegate/engine.py:37 | ran the samples live: findings appear with the model's plan below them
- "**Model fix codes are filtered.**" | src/pavegate/engine.py:23 | live: "use_contract" was shown as rejected
- "**A rule table backs up the model.**" | src/pavegate/engine.py:60 | live: the PHI sample plan left one finding, the page said the rule table repaired it
- "**The model request is small.**" | src/pavegate/domain.py:124 | read prompt(): codes and fix text only; an unparseable spec is the other case and fails
- "Six invented pipeline specs, one of them with no faults" | src/pavegate/domain.py:152 | six buttons on the live page
- "The checker lists three findings, and a corrected spec follows." | src/pavegate/domain.py:156 | live page
- "A table shows results for each kind of finding over six labelled specs." | src/pavegate/engine.py:70 | pressed Run eval live
- "text within the length limit that is not valid INI makes the review request fail, and the page stays on \"Running...\"." | src/pavegate/domain.py:50 | typed "hello" live: HTTP 500
- "a spec longer than 8000 characters is refused." | src/pavegate/api.py:18 | posted 8001 characters: 422

## Not run

- The Docker image was not built: no Docker daemon here.

## Pictures

- docs/main.webp and docs/after.webp: pending, made later by a script.

## Unsure

- None.
