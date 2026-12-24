# Claims in the README of fry-station-ops-board

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 12:05, 13:20 | src/fryboard/seed.py, OUTAGE is minutes 125 to 200 of a shift that starts at 10:00
- 05 | the minutes of 12:05, see the line above
- 106 | live page after step 2; seed.buffered_batch holds back the heartbeats, baskets and fault of minutes 125 to 200

## Sentences

- "Some stores get a fixed text, because the draft failed the check" | src/fryboard/ai.py:165 | asked the live app three times for each store: the model's draft was used for two of five, and refused for the other three
- "A draft is refused when a number is neither in that text nor the count of faults, or when the check cannot match it to the words around it." | src/fryboard/ai.py:108 | passed it 41 sentences: numbers in words and swapped totals were refused
- "A real number in a wrong sentence can still pass, and so can "a third". Most claims without a number, such as "none were late", are not checked." | src/fryboard/ai.py:78 | "The station missed 132 baskets", a wrong start time and "None of the baskets were late" were all accepted
- "one that needs no key and no model name" | src/fryboard/ai.py:141 | read the request: messages and max_tokens in the body, no authorization header

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Python 3.12, Node 22 and PostgreSQL 15.
- `LLM_GATEWAY_URL` was not set in the local run, so the local report used the fixed text.
- In step 5 the live model's draft was refused for Mill Road. Drafts for Airport Plaza and Campus Center passed the check on the live app.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows the board after **Reset sample shift**. `after.webp` shows step 5 for the store Mill Road. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
