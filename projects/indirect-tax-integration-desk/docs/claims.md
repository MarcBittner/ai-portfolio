# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "An open tax exception stops the posting. The server refuses a missing rule, a missing or expired certificate, and a tax difference." | src/taxdesk/store.py:120 | Posting INV-1002, INV-1004 and INV-1006 answered 409
- "The limits: a document that timed out is marked blocked too, but Retry posting posts it." | src/taxdesk/store.py:120 | After the timeout INV-1005 was blocked with "ERP did not confirm the posting", and the second post wrote the ledger entry
- "A new certificate needs a number and an expiry on or after the document date, so an invented number clears the exception." | src/taxdesk/store.py:150 | An empty number, a blank number, a date that is not a date and an expiry before 2026-12-03 were refused. Expiry 2026-12-03 was accepted. Break attempt: number "x" with a 2028 date let INV-1002 post
- "A retry does not post twice. The ledger holds one entry per document, and a second request gets that entry back. The limit: the ledger is in memory. The sample timeout records no entry, so a reply lost after a successful posting is not acted out." | src/taxdesk/store.py:119 | Browser: retry posts, Send again answers "Already in the ledger. Nothing posted twice.". Code read: the timeout is raised before the ledger entry is written
- "A rule change is tried first. It is run against the documents on file, and the result marks posted ones that need an adjustment. The limit: the app shows the adjustment but does not make it. The old amount stays in the ledger." | src/taxdesk/store.py:175 | Break attempt: after INV-1001 posted 3000.00, a 7% rule was flagged as changing a posted document; once published, the ledger still held 3000.00 and the engine said 3360.00
- "The author does not approve their own change. Names are compared without case or outer spaces, and the refusal is logged. The limit: names are typed and there is no sign-in, so a second name is not proof of a second person." | src/taxdesk/store.py:203 | "Sam" and " sam " refused with 403. Break attempt: "Samuel" was accepted
- "The tiles show 3 blocked exceptions, 5 ready to post and 0 posted." | src/taxdesk/store.py:218 | Browser after reset: 3, 5 and 0
- "Audit log: each entry carries a short hash made from its content and the entry before. The app does not check the chain itself." | src/taxdesk/store.py:90 | The chain was recomputed and matched. Break attempt: an edited entry was shown without a warning

## Not run

- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the repository catalog, because the old README named none.
