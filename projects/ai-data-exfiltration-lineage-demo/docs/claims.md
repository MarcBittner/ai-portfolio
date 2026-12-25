# Claims behind the README

Local runs used the "Run it" commands on Python 3.13. API attempts used FastAPI's test client; model replies were stand-ins set in place of the gateway call. The Try it steps on the live address were driven in Chromium.

- "Code decides; the model words the explanation." | src/exfil_lineage/api.py:126 | Narrate evaluates first, then asks; stand-in replies did not change the decision
- "The reply has to carry the right decision word." | src/exfil_lineage/narrate.py:32 | Blocked case: "Allowed, no problem." replaced. Accepted, as the limit says: "This was not blocked.", "Blocked: 5,000 customers lost.", "Unblocked, go ahead.". A list reply and a null content both gave HTTP 500
- "Labels travel with the data." | src/exfil_lineage/lineage.py:19 | Customer list through copy, summarize, rename, encode, export, paste: still blocked. Approved redact cleared it; with three emails pasted it was blocked again. Approved redact on the payments source kept source-code
- "Two exemptions let pasted text through." | src/exfil_lineage/lineage.py:54 | Example access key with approved publish: allow. Same key with the test-fixture source: allow
- "The scorecard shows the miss." | src/exfil_lineage/scoring.py:23 | Live Scorecard: 15 of 16 exact and 1 missed; content-only 4 of 16
- "On 16 cases in scope, lineage gets 15 exactly right and allows one risky case, a photographed screen retyped by hand." | src/exfil_lineage/scoring.py:23 | Live Scorecard; the one differing row is the photographed screen
- "The content-only check gets 4 exactly right." | src/exfil_lineage/scoring.py:23 | Live Scorecard: 4 of 16
- "devices outside the Windows, macOS and Linux pilot groups are reported as out of scope, with no decision on the data." | src/exfil_lineage/lineage.py:39 | Device group eu-entity in a custom case: out_of_scope, no labels
- "dashed US social security numbers, some card numbers that pass a checksum, three or more email addresses" | src/exfil_lineage/classify.py:59 | Three addresses pasted: customer-pii

## Not run

- A real gateway on the local run. On the live address one explanation request returned model-written text.
- The Dockerfile was not built.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
