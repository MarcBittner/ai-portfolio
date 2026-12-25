BACK 4
7 of the 10 projects have no false line. A browser (Chromium) was used, on the live addresses.

Read: `claude/readme-batch-w2-08-corrections-jv5hv0` at ddf4987af15e40543076eb6fb73a64e8b5b73066. It changes only README.md and docs/claims.md in ten projects. This was a full first look at all ten. The ten lines sent back in the first verdict (5 false, 5 vague) are now right.

| Project | False lines | Vague lines | Try it | check |
|---|---|---|---|---|
| bill-pay-orchestrator | 1 (caption) | 0 | walked: ok | pictures not on the branch |
| club-platform-change-review | 2 | 2 | walked: ok, on a live address the README says does not exist | pictures not on the branch, nor on main |
| demand-response-settlement-desk | 0 | 2 | walked: ok | pictures not on the branch |
| enclave-identity-threat-desk | 0 | 1 | walked: ok | pictures not on the branch |
| gated-content-salesforce-sync | 0 | 1 | walked: ok | pictures not on the branch |
| pod-release-commitments | 0 | 1 | walked: ok | pictures not on the branch |
| publisher-ad-slot-blocks | 1 | 0 | fails at step 2 | pictures not on the branch; 2 false alarms |
| service-request-decision-desk | 0 | 2 | walked: ok, the first letter took over 30 seconds | pictures not on the branch; 1 false alarm |
| ticket-to-test-gate | 0 | 0 | walked: ok | pictures not on the branch |
| upfit-truck-inventory | 0 | 0 | walked: ok, the listing fell back to the template because the model did not answer | pictures not on the branch |

The check also reported `projects-ci.yml` and `badge.svg` as 403 for all ten. That is this session's GitHub access, not a README fault.

## FALSE

- `projects/publisher-ad-slot-blocks/README.md:23` | FALSE | "Both readings are shown side by side." | Not on the live site when the step is followed as written. After step 2 the page reads "Space reserved: not loaded yet · not reserved: 0.066". The page opens on `publisher-ad-slot-blocks-demo.tanglement.dev`, but the form behind **Load ads** points to `publisher-ad-slot-blocks.demo.tanglement.ai` (theme/bench.php:17 with docker/wp-config.php:7-8, which uses the host name the server receives). The readings sit in session storage, which is separate per host (plugin/slots.js:26-28), so the first one is lost. Seen in 5 of 5 fresh sessions at three screen widths. Loading once more with the box ticked shows both. This is a fault in the app or its hosting: best fixed there, otherwise the step has to change. Line 32 ("next to the last one with the other setting") has the same cause and is not counted again.
- `projects/club-platform-change-review/README.md:3` | FALSE | "Live demo: none" (badge) | `https://club-platform-change-review-demo.tanglement.dev/` answers 200 with this app. All five steps work there, with the same figures (+$2,788.22, +$497.12, $314.26). The empty address in the project list is out of date.
- `projects/club-platform-change-review/README.md:13` | FALSE | "Live demo: none, run it on your own machine" | Same as above. When it is corrected, also change line 21 ("Start it as shown under Run it") and docs/claims.md:17 ("No live address").
- `projects/bill-pay-orchestrator/README.md:18` | FALSE | "Bills due, the steps of one payment, and the providers" (caption) | The picture now on main shows no payment. The box reads "Press Pay on a bill." The second picture is the one that shows steps. Main still has this caption.

## Captions that main has already corrected (not counted)

The pictures were added on main after this branch, for nine projects. Main also has new captions for them. The branch still has the old ones, which do not fit the pictures. Do not merge these lines back over main:

- `demand-response-settlement-desk:19` and `:45`: the first picture shows **1. Enrollment**, not the settlement tab; in the second the trace is cut off and belongs to a line that matches.
- `enclave-identity-threat-desk:46`: the audit log is not in the picture.
- `gated-content-salesforce-sync:44`: the value Salesforce expects is not in the picture.
- `pod-release-commitments:19` and `:48`: no team health table in the first, no refused sign-off in the second.
- `publisher-ad-slot-blocks:45`: one reading, not both.
- `service-request-decision-desk:20`: no request is open.
- `ticket-to-test-gate:18` and `:50`: the first shows a ticket before any run; the second shows a merged test, not a flaky one.

I looked at all 18 pictures. Each is 1360 px wide. The largest is 101,148 bytes, which is under 100 KB counted as 102,400 bytes. The two club pictures answer 404 on main.

## VAGUE

- `projects/club-platform-change-review/README.md:23` | VAGUE | "The table ... ends with a delta of +$2,788.22 per month" | The table ends with **Monthly total**. The delta is a line below it (src/Page.php:69-70).
- `projects/club-platform-change-review/README.md:40` | VAGUE | "Each line is a quantity times a price from one table" | The load balancer and NAT lines each add two such products (src/CostEstimator.php:29-38).
- `projects/demand-response-settlement-desk/README.md:23` | VAGUE | "under the emergency capacity program" | The column is called **PJM capacity (emergency)**. The standard asks for the exact name.
- `projects/demand-response-settlement-desk/README.md:88` | VAGUE | "There is one past event" | One event can be settled, but the data also holds an event day on 8 July, and the $13.79 difference depends on it (Store.cs:98).
- `projects/enclave-identity-threat-desk/README.md:34` | VAGUE | "Accounts with a risky mix of roles, no smart card, or a high-level role left unused" | Leaves out one case the panel reports: an AI agent that holds a standing high-level role (Posture.java:35-37).
- `projects/gated-content-salesforce-sync/README.md:61` | VAGUE | "`Delivery.php` works out the pace of each campaign with one SQL query" | The query only counts the leads. The pace is worked out afterwards in PHP (app/Leads/Delivery.php:33-47).
- `projects/pod-release-commitments/README.md:43` | VAGUE | "The page plays the release 4000 times" | The server does it, in `Forecast.java`, as the diagram says.
- `projects/service-request-decision-desk/README.md:13` | VAGUE | "Several people must review the request first" | Not for each request: the transportation request needs only one review (Seed.cs:16).
- `projects/service-request-decision-desk/README.md:27` | VAGUE | "A letter appears" | On the first try the page still said "Working…" after 30 seconds (the limit is 40, Program.cs:8). A repeat of the same request took under a second. Say that it can take up to 40 seconds.

The first three lines can be understood without a technical background in all ten.

## What was run

- Tests, all passed: bill-pay 10, club 12, enclave 8, gated-content 14 PHP and 4 web, pod-release 6 Java and 1 web, publisher PHP checks and 3 Node, service-request 12 and 1 web, ticket-to-test 26, upfit 17 (in-memory store). For demand-response 6 of 9 passed. The other 3 need a database and were not run.
- The gap named in the publisher README is real on the live site: `/wp-login.php` answers 403 and `/wp-login.php/` answers 200. The other two addresses in that sentence were not called, because that would mean posting to the live site; the server pattern is the same for them (docker/apache.conf:4).
- Not run: the `docker` commands (no Docker service here), upfit on SQL Server, and the language model checks with a stand-in model. A draft from the live model passed the letter checks. The upfit listing was not seen from a model.
- Downloads for the enclave tests were refused twice with "too many requests" and worked on the third try.

## What the check should have caught

- "Live demo: none": try `https://<name>-demo.tanglement.dev` whenever a README or the project list says there is no live demo.
- A form or link that leaves the live host: load the live page and flag a form address on another host. That finds the publisher fault.
- Captions: flag a branch whose picture already exists on main with another caption, and list captions for a person to compare. A script cannot judge the picture itself.
- Pictures: look on main as well as on the branch before saying they are missing.
- False alarms: `/xmlrpc.php/` and `/wp-comments-post.php/` with a slash at the end, and the button "Sign Social work review", which the code puts together from two parts (web/src/Detail.tsx:36). Main has less exact wording in both places: the code marks are gone, and the button is no longer named. The branch is better there.

Minutes spent: about 14 by the session's clock.
