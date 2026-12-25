# Claims checked for this README

- "Code does the assessment." | src/spa/plan.py:31 | pytest; python -m spa.evaluation
- "the scanner has 13 rules and is not a full review" | src/spa/scan.py:32 | counted RULES: 13
- "The model text is screened." | src/spa/narrate.py:48 | live demo summary passed; the Eval screen's wording checks
- "Audit-ready needs something shown." | src/spa/plan.py:58 | live demo: Mark done with no link was not credited
- "An unknown framework is refused." | src/spa/catalog.py:147 | live demo: the fedramp button showed the refusal
- "Catalog: 27 controls" | src/spa/catalog.py:135 | counted CONTROLS: 27
- "the row leaves the plan even when its link is rejected" | src/spa/plan.py:61 | read assess

## Not run

- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
