# Claims in the README of fry-station-ops-board

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 12:05, 13:20 | src/fryboard/seed.py, OUTAGE is minutes 125 to 200 of a shift that starts at 10:00
- 05 | the minutes of 12:05, see the line above
- 106 | live page after step 2; seed.buffered_batch holds back the heartbeats, baskets and fault of minutes 125 to 200

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Python 3.12, Node 22 and PostgreSQL 15.
- `LLM_GATEWAY_URL` was not set in the local run, so the local report used the fixed text.
- In step 5 the live model answered, but its draft claimed a repair and was refused. A report that passed the check was seen only in the tests, not on the page.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows the board after **Reset sample shift**. `after.webp` shows step 5 for the store Mill Road. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
