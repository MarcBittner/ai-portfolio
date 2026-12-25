# Claims behind the README

- "Typed rules, not the model, decide whether a step is allowed." | src/cdpcd/engine.py:57 | check() takes only step ids and the scenario; live page refused each tempting plan; copy-snapshot-to-region-b was allowed in new-ehr-feed, as the limit says.
- "A plan with a refused step among its first 10 is not applied." | src/cdpcd/api.py:66 | tests/test_api.py refused plan answers 409; a plan with a refused 11th step was accepted, as the limit says.
- "A model plan is used only if it passes the gate and reaches the goal." | src/cdpcd/planner.py:43 | live page: an accepted model plan labelled "model"; local without a gateway: search plan labelled.
- "Applying needs a name." | src/cdpcd/api.py:68 | local API: a blank name answered 403.
- "The limit: the server accepts up to 12 steps, and the audit entry lists steps 11 and 12 unchecked." | src/cdpcd/engine.py:59 | local API: ten allowed steps plus a refused eleventh applied, and the entry listed the eleventh.

## Not run
- The Docker image was not built; the README does not use it.

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
