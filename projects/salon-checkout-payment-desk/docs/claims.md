# Claims

Checked with Node: `npm test` (12 of 12 pass), the built server on a local port, curl calls and a Chromium walk of the local page.

- "A lost reply is settled by asking the processor." | src/payments.ts:90 | local walk: unknown, then captured and balanced
- "The desk looks up the payment's key and does not charge again." | src/payments.ts:92 | same walk: processor total stayed $190.55
- "The limit: press a terminal button again instead while the result is unknown, and offline or decline can overwrite it." | src/payments.ts:81 | curl: drop, then offline with the same key gave device_offline
- "The books then break and the next payment can charge twice." | src/payments.ts:81 | curl: next payment with a new key, ours 16095 against processor 32190 (no tip)
- "Repeating a refund key returns the first refund." | src/payments.ts:101 | walk: Refund twice, one refund line
- "The same key with a different amount is refused." | src/payments.ts:102 | read the code; covered by the refund test
- "Code computes the assistant's amounts." | src/assistant.ts:85 | test "the model cannot choose a refund amount: code computes it"
- "Known patterns are filtered before the assistant reads a question." | src/assistant.ts:55 | walk: override phrase blocked; test covers card and email redaction
- "Certain override phrases are blocked, and card numbers written with spaces or hyphens and simple email addresses are masked." | src/assistant.ts:25 | walk and the redaction test; a dotted card number was not matched by the pattern
- "Each session also has a budget of 5000 micro-dollars for the assistant." | src/assistant.ts:21 | walk showed the spend; test "budget downshifts to the small tier, then stops"
- "From 60% it switches to a cheaper price tier, and once spent it stops answering while checkout keeps working." | src/assistant.ts:57 | same test
- "Each session lives in memory, and past 300 sessions the least recently used one is dropped." | src/server.ts:16 | read the code
- "The processor holds a charge of $190.55, but the payment shows unknown." | src/payments.ts:81 | local walk after Tip 20% and the drop button

## Not run

- Live address: the demo is switched off (it redirects to the source folder), so the Try it steps were run on a local copy.
- `docker build`: not run, images are not built here.

## Pictures

- pending; there is no live demo to take them from

## Unsure

- none
