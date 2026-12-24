# Claims behind the README

App runs used the "Run it" commands on Python 3.13 and Node 22, driven in a local Chromium.

- "The score shows its arithmetic." | src/revfloor/signals.py:92 | Page shows "62 - 12 - 10 - 9 - 8 + 4 = 27". Script over the ten deals: parts add up to the shown score, and the 5 to 97 bounds were not reached. Attempt to break it: "We have not approved this" matches the good-sign rule, which is the stated limit
- "A claim citing a quote that does not exist is removed." | src/revfloor/signals.py:153 | Guardrail box: "2 claims were removed before they reached you". Attempt to break it: "The CFO approved everything." citing a real quote was kept, as was an invented next step, which is the stated limit
- "An email claim must repeat a fact from its document word for word." | src/revfloor/library.py:46 | Drafted with the box ticked: one sentence marked "no source in this asset". A fact with one extra space was marked; "3x return guaranteed?" labelled as a question was not, which is the stated limit
- "A refused change is undone on the page." | web/src/store/api.ts:93 | Pressed the move button on the deal in legal review: "Rolled back: Contract is in legal review", stage still Proposal
- "Practice scoring follows visible rules." | src/revfloor/practice.py:133 | Six suggested lines: mood 48, 62, 74, 82, 94, 99, score 100. A pressure line took the mood from 40 to 25. Attempt to break it: "what what 1 fair makes sense?" four times and "book 1 fair?" scored 100
- "The buyer's mood climbs from 40 to 99." | src/revfloor/practice.py:74 | Sent the six suggested lines: mood 48, 62, 74, 82, 94, 99
- "A search with 144 results drew 15 rows." | web/src/screens/Library.tsx:181 | Searched "payback": "144 assets, drawing 15 rows"
- "A deal starts at 62, and each rule adds or removes fixed points with its reason." | src/revfloor/signals.py:10 | Same run as the first line

## Not run

- The live address: this network refuses outside hosts. The Try it steps were done on a local run instead.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
