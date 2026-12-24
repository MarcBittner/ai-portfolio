# Claims: lab-order-interface-desk

Run on a local copy with the printed commands (7 tests passed) and a Chromium walk of the page.

- "Readiness is worked out from the records." | src/orderdesk/desk.py:132 | Lakeshore went from not ready to GO after the mapping and the sign-off. Closing R-1 by hand made the overdue check pass, so the README names that limit
- "Each cause accepts one kind of fix." | src/orderdesk/desk.py:70 | Tried the four other actions on each of the six held messages: all refused. An order with an unknown code and no provider reported only the code
- "One mapping releases the orders it was blocking." | src/orderdesk/desk.py:77 | "Replayed 2 held orders", M1003 and M1007 delivered. Mapping LAB7002 to MRD-BM was accepted as well, so the README names that limit
- "The weekly status comes from the same records as the screens." | src/orderdesk/desk.py:151 | Text matched the tiles: one on hold, one overdue, Lakeshore GO. Closing an item emptied the text

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
