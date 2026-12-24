# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "A repeated request makes one delivery." | src/integration.ts:258 | `npm test`, 10 tests passed; pressed Send the same request again
- "The server keeps a key for each request and a hash of its body, so a repeat gets the first answer back and a changed body is refused." | src/integration.ts:262 | pressed Same key, different body: 409
- "A sender that makes a new key for a retry still creates a second delivery." | src/integration.ts:257 | changed the key and sent the same order: a second delivery
- "A changed or old message fails the check." | src/integration.ts:124 | `npm test`, 10 tests passed; pressed Verify a tampered body
- "The signature covers the body and the time, and is good for 300 seconds." | src/integration.ts:8 | moved the clock ten minutes and verified: too old
- "A genuine message sent twice inside that window passes twice, so the receiver also has to remember event ids." | src/integration.ts:380 | verified the same event twice in the window: valid both times; pressed Resend: marked as a duplicate
- "A failed event is kept, not dropped." | src/integration.ts:406 | `npm test`, 10 tests passed; walked an outage on the page
- "It is tried three times, with waits of 30 and 120 seconds, then set aside for a person to send again." | src/integration.ts:7 | walked an outage: retrying, then set aside after three attempts
- "Events live in memory, so a restart loses them." | src/integration.ts:360 | read the code: maps in memory only
- "A customer's key reads only that customer's deliveries." | src/integration.ts:284 | `npm test`, 10 tests passed; asked for another customer's delivery: 404
- "A key also carries a list of what it may do, and a read-only key cannot create." | src/integration.ts:210 | created with a read-only key: 403
- "The screen itself is not covered: the demo routes under `/api/` have no sign-in and show the data and keys of all sample customers." | src/app.ts:41 | opened /api/demo without a key: all sample customers and keys
- "The page opens on port 8080." | src/main.ts:3 | `npm start`: listens on the port in `PORT`, else 8080
- "Tests: 10 tests cover keys, repeats, signatures, retries, replay, statuses and the board." | test/integration.test.ts:40 | `npm test`, 10 tests passed
- "Ten items to sign off before launch" | src/integration.ts:155 | signed all ten: the board says ready
- "After three failed attempts the event is set aside." | src/integration.ts:6 | walked it on the page

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.
- Delivery of an event to a real address: the app has no code for it.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
