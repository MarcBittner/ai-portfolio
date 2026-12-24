# Claims

Run on a local copy (Node 22, `npm start`) with a scripted Chromium, and with direct calls to the server.

- "Approvals go to a named person, in order." | app/acls/approval_write.js:3, app/acls/approval_write.js:5 | Pressed Approve as the requester: refused by the access rule. `npm test` covers an approver out of turn. The stuck system owner was tried by submitting as the system owner.
- "One outage raises one incident, and the retry gives one grant." | app/workflow/provision_access.js:3, app/workflow/provision_access.js:38 | Approved with the service down, retried while down (still one incident), retried with it up (one grant). The lost-reply limit is read from the script: the service is called again whenever no local grant exists.
- "A rule change runs against the old release too." | src/app.js:204, tests/app.test.js:47 | Pressed Run acceptance checks: 1.0 passed 4 of 6, 1.1 passed 6 of 6, and the two failures on 1.0 are the ones marked NEW.
- "The faster report gives the same answer." | src/app.js:211, tests/app.test.js:53 | Ran both scripts at 2,000 and 20,000 rows: the reports matched.
- "The report is the same, but 15,001 database queries become 2." | src/app.js:211, tests/app.test.js:56 | Slow report at 20,000 rows: 15,001 queries and then 2. At 2,000 rows the test expects 1501 and 2.
- "The request list follows a read rule." | app/acls/request_read.js:1, src/app.js:150 | Read the state as a user with no part in the request: no requests in the list.
- "Limit: the table of grants, calls and incidents below it has no such rule and is shown to all users." | src/app.js:157 | Same user: the grants, incidents and calls were still returned.
- "The standards check scans text." | src/standards.js:14 | Checked a loop without braces and a `forEach`: no finding for either.
- "The past-date check runs only in the browser" | app/client_scripts/on_submit_dates.js:3 | Sent an end date in 2020 straight to `/api/submit`: accepted.

## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- `package.json` says MIT, the LICENSE file in this folder says all rights reserved. The badge follows the LICENSE file.
