# Claims

Checked with Node 18, 20 and 22: `npm test` (6 of 6 pass) and a Chromium walk of the live address.

- "The model only suggests search filters." | src/ask.ts:54 | read the code; live page reported "Read by a language model, checked against your words"
- "It is asked for area, food and noise level." | src/ask.ts:81 | read the system prompt
- "Party size, price and time come from fixed rules over your words." | src/ask.ts:58 | test "a plain request becomes filters, and the model cannot override the words"
- "The limit: it may suggest a food or noise level your sentence does not name." | src/ask.ts:60 | read the code
- "A suggested value does not replace what the rules found, and a suggested area needs the letters of its first word somewhere in your text." | src/ask.ts:59 | read the code; same test
- "A failed, slow or unreadable reply falls back to the rules." | src/ask.ts:91 | test "search falls back to rules when the model is unreachable"; slow and unreadable read in code (9 s timeout, try block)
- "The database holds one live booking per table." | src/book.ts:23 | test "one table is sold once, retries are safe and a cancellation reopens it"
- "A unique index refuses a second one." | src/book.ts:23 | same test
- "A repeated request key gets no second deposit." | src/book.ts:69 | same test
- "The limit: the page makes a new key on each press, so there the index is what refuses a second booking." | web/app.ts:84 | read the code
- "A $50 test deposit shows under Reservations, and the row leaves both tabs." | src/book.ts:5 | live walk with two tabs
- "Without sign-in, any visitor can cancel or reset." | src/server.ts:67 | read the code

## Not run

- `docker build`: not run, images are not built here.
- A run with my own model endpoint: not done; the live demo's own model answered.

## Pictures

- pending

## Unsure

- none
