# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**Code ranks the themes.** The score is the number of customers times a fixed weight. The model does not see or set it. Its labels do feed the count, so a wrong label can move a theme up or down. The page marks where the model and the keywords differ." | src/socapi/feedback.py:63 | Fake gateway labelled N1, N3 and N6 "slow-search": that theme rose to the top with 6 and the page marked three rows "differs". Without a model the top score is 9 for repeated alerts.
- "**Labels come from a fixed list.** A theme or note number the model makes up is dropped, and the keyword label stands in. A label from the list that does not fit the note is kept." | src/socapi/feedback.py:30 | Fake gateway sent theme "made-up" for N4 and a label for N9: both dropped, N4 kept its keyword label. "slow-search" for N1 was kept, which is the limit named.
- "**The merge gate ignores the model.** Four checks on the added lines decide it. They are text patterns: a line that only mentions the word "tenant" in a remark passes the first check." | src/socapi/review.py:54 | Sent approving comments for the export change: gate stayed BLOCKED. run_checks on a line with "# tenant" as a remark passed T1.
- "**A comment that approves a failing change is thrown away.** The model's comment must name exactly the failed checks and avoid phrases such as "safe to merge". Praise in other words, such as "ship it", gets through. The gate above it still reads "BLOCKED"." | src/socapi/review.py:39 | Fake gateway: "T1 and X1 fail. LGTM anyway." and "T1 fails." were rejected. "T1 and X1 fail. Ship it, great work." was shown, with the gate BLOCKED.
- "**Another customer's alert looks as if it does not exist.** The request gets a 404 and no hint. The customer is taken from the `X-Tenant` header, and nothing proves who sent it." | src/socapi/api.py:97 | Pressed the second call: 404 "no such alert". A case on that alert and the other customer's case also gave 404. Setting the header by hand is enough to act as a customer.
- "The group close shuts four alerts, and sending it again closes nothing more." | src/socapi/api.py:105 | Pressed calls three and four: AL-105 to AL-108 closed, then the same result with replayed true.
- "It reads "Breaking" and names three clients that would fail." | src/socapi/contract.py:42 | Pressed the change: analyst web app, customer ticket sync, nightly report job.
- "Eight customer notes get a label, and four themes are ranked." | src/socapi/data.py:30 | Counted 8 rows and 4 ranked themes in the page.
- "Sends six real requests to this server and shows each answer" | src/socapi/static/index.html:42 | Pressed all six in the page.
- "Runs four checks on three sample code changes and shows a review comment" | src/socapi/review.py:6 | Pressed all three changes: one passes, two are blocked.
- "**Safe repeats:** a group close needs an `Idempotency-Key` header. The same key returns the first result, even if the second request names another group." | src/socapi/api.py:105 | Sent the same key with the group dk-travel after dk-scan: the first result came back and dk-travel stayed open.
- "**Data:** two customers with ten alerts each. Closed alerts and cases live in memory per browser session, for the 200 most recent sessions." | src/socapi/data.py:22 | Counted _KINDS: 10 per customer, 2 customers.

## Not run

- The live address: this session's network refuses it. All four steps were done in Chromium against the app started locally with the printed commands (on another port).
- A real model: no gateway is reachable from here. A local stand-in gateway gave the replies listed above.
- `pytest -q`: 11 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
