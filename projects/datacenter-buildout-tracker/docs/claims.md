# Claims

- "**Code finds the problems.**" | src/buildout/detect.py:23 | live: a model label differed from the rules and the sites were unchanged
- "**A change is applied only after approval.**" | src/buildout/planner.py:240 | live: apply before approve refused
- "**A gate blocks large changes.**" | src/buildout/planner.py:55 | live: oversized change blocked, approve refused
- "**Model brief text is screened.**" | src/buildout/brief.py:62 | faked texts with no digits passed; live wrong summary passed
- "Frankfurt is 6 days late, and Singapore is over its power limit." | src/buildout/data.py:91 | live page
- "Nine messages labelled delay, damage, ok or info" | src/buildout/feed.py:22 | live feed table
- "Nine messages labelled delay, damage, ok or info" | src/buildout/feed.py:12 | read in code
- "**Analyze** replaces the change list, so an unapplied approval is lost." | src/buildout/planner.py:223 | approved, analyzed again, apply refused
- "through the API, two proposals for one order can both be applied, which adds the price premium twice." | src/buildout/planner.py:125 | two proposals for PO-2203: unit price 220 became 307
- "up to 200 browser sessions" | src/buildout/api.py:25 | read in code

## Not run

- The Docker image was not built: no Docker daemon here.

## Pictures

- docs/main.webp and docs/after.webp: pending, made later by a script.

## Unsure

- None.
