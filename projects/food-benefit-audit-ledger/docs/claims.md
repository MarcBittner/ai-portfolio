# Claims

- "A repeated request returns the first authorization." | src/service.ts:55 | pressed Request then Send the same request again (Replayed); POST with the same key and 22 meals answered 400
- "A repeat of an applied delivery is not added again." | src/service.ts:108 | shipment s1 resent after processing: already applied; s1 sent for another authorization was also treated as applied
- "A message that keeps failing is set aside." | src/queue.ts:33 | delivery for AUTH-9999: received three times with the clock advanced between, then queue showed dlq 1
- "Once it has been received three times, a later pass that reaches it moves it to a dead-letter list." | src/service.ts:43 | same run
- "Editing an earlier event shows in the chain check." | src/ledger.ts:38 | pressed Edit event #2: chain BROKEN at event 2. Rehashing or truncating was judged by reading verify()
- "The member's name field reaches the ledger as a token." | src/service.ts:65 | read the ledger and audit packet in the app: mbr_ token only; npm test checks the name is absent from the events

## Not run
- The live address: this session's network does not allow it. The Try it steps were done in Chromium against a local server.
- docker build: not run.

## Pictures
Pending.

## Unsure
None.
