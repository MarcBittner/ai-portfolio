# Claims

- "It issues 120 passes, with 0 oversold and 0 charged twice." | lib/sales.ts:88 | live address: Safe row 120, 0, 0
- "The same buyers get more passes than the limit, and some are charged twice." | lib/sales.ts:72 | live: Naive row 500, 380 oversold, 100 charged twice
- "The two taps become one pass." | app/page.tsx:92 | live: one pass, "Same purchase sent again"
- "Show the pass at the front door twice: the second try is refused." | app/page.tsx:121 | live: "already used at this door"
- "The rush runs 400 buyers against 120 passes." "One in four sends the same purchase twice." | lib/sales.ts:88 | live table; test expects 500 requests
- "One transaction claims the purchase key and a seat." | lib/sales.ts:35 | read buySafe; `npm test` passed with PostgreSQL
- "Limit: the charge is a 15 ms pause that cannot fail, and it comes after the pass is saved." | lib/sales.ts:69 | read chargeCard and the order in buySafe
- "A tap reuses the key of a purchase still waiting." | app/page.tsx:86 | live: two offline taps, one pass
- "Limit: the first answer to arrive clears the key, so a later tap can start a second purchase while another is unanswered. Reloading loses the key." | app/page.tsx:74 | second reader: delayed answers in a browser gave 2 passes
- "A scanner can check a pass with no signal." | lib/pass.ts:30 | live: front door offline admitted; test verifies signature
- "Limit: offline it does not check which night the pass is for." | app/page.tsx:117 | read the offline branch: only readPass and the seen set
- "Limit: it is one of several ways to get this wrong." | lib/sales.ts:72 | read buyNaive
- "Capacity:** a rush has 120 passes to sell. A night opened from the page has 200." | app/api/night/route.ts:8 | read the routes and rush()
- "Later requests delete nights more than an hour old." | lib/sales.ts:15 | read openNight and its callers
- "Rushes:** one server process runs them one at a time." | app/api/rush/route.ts:5 | read the queue
- "Pool:** 8 database connections, so the answer times include waiting for one." | lib/db.ts:19 | read pool max
- "Anyone who can reach the server can buy, scan or start a rush." | app/api/buy/route.ts:4 | read the four routes: no check of a user
- "Tests:** 5 tests." | tests/door-rush.test.ts:8 | `npm test` with PostgreSQL 16: 5 passed; without DATABASE_URL: 1 passed, 4 skipped
- "A retry with the same key gets the same pass back while the night is kept, about an hour." | lib/sales.ts:35 | `npm test` same-key test passed

## Not run

- `npm run dev`: not used. `npm ci`, `npm test`, typecheck and `npm run build` were run. The Try it steps were run on the live address.
- PostgreSQL 15, which the image uses: tests ran on 16.

## Pictures

Pending. main.webp: after step 2. after.webp: after step 5.

## Unsure

Nothing.
