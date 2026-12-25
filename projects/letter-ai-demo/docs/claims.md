# Claims behind the README

App runs used the "Run it" commands in a fresh copy on Python 3.13 and Node 22. The Try it steps were also done in Chromium on the live address.

- "The score shows its arithmetic." | src/revfloor/signals.py:93 | Page shows "62 - 12 - 10 - 9 - 8 + 4 = 27". Script over the ten deals: 62 plus the points equals the score; the 5 to 97 bounds were not reached
- "A deal starts at 62, and rules add or remove fixed points, each with a reason." | src/revfloor/signals.py:10 | Same script
- "Limit: the rules match words, so a buyer quote saying \"We have not approved this\" counts as a good sign." | src/revfloor/signals.py:26 | Added that quote to a copy of one deal: score went from 32 to 39
- "Moving a deal's stage does not change its score." | src/revfloor/api.py:83 | Moved Northgate back to Evaluation: score stayed 27
- "A brief claim citing a quote the deal lacks is left out." | src/revfloor/signals.py:161 | Guardrail box listed the invented claim citing D-104.c9. Script: a claim citing another deal's quote was removed
- "A false sentence citing a real quote passes." | src/revfloor/signals.py:161 | Script: "CFO approved all." citing D-104.c1 was kept, and a question citing a made-up id was kept
- "An email claim must match its document's fact word for word." | src/revfloor/library.py:53 | Script: a fact with one added space came back unsupported; a framing sentence with a new promise came back ok
- "Limit: Copy still includes it until you press Remove 1." | web/src/components/DraftPanel.tsx:33 | Read the clipboard: the invented sentence was there before Remove 1 and gone after
- "A refused stage move is undone on the page." | web/src/store/api.ts:93 | Meridian Foods with the request delayed: Negotiation shown first, then Proposal and "Rolled back: Contract is in legal review"
- "Practice scoring follows a visible scorecard." | src/revfloor/practice.py:133 | Sent the six suggested lines: scorecard filled, 100 / 100
- "It lists six targets, and \"You must sign today\" takes the mood from 40 to 25." | src/revfloor/practice.py:97 | Script: mood 25
- "\"Sign now or lose this price\" is not read as pressure, and five nonsense lines with the right words scored 100." | src/revfloor/practice.py:14 | Script: no pressure intent; "what what 1 fair makes sense?" four times and "book 1 fair?" scored 100 with each buyer
- "The buyer's mood climbs from 40 to 99." | src/revfloor/practice.py:74 | Live address: 40, 48, 62, 74, 82, 94, 99
- "Tests: 24 API and 46 page tests passed." | pyproject.toml:21 | python3 -m pytest -q: 24 passed; npm test: 46 passed
- "Moves backward may skip stages." | src/revfloor/api.py:141 | PATCH moved D-107 from Negotiation to Discovery
- "Needs Python 3.11 or newer and Node; tested on Python 3.13 and Node 22." | pyproject.toml:11 | Ran the "Run it" block on Python 3.13.18 and Node 22.24; older versions were not tried

## Not run

Try it was not tried on a phone-width window; the steps say desktop.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
