BACK 5
6 of the 10 projects have no false line. A browser (Chromium) was used, on local copies only: the live addresses are refused by this session's network, so no live address was opened.

Read: `claude/readme-w2-08-qzr1xt` at cea9c6121d96e2fe628ab6f98d2fd39f4e0c7b32. The branch changes only README.md and docs/claims.md in ten projects.

| Project | False lines | Vague lines | Try it | check |
|---|---|---|---|---|
| bill-pay-orchestrator | 1 | 0 | live: not walked; local copy: ok | pictures missing |
| club-platform-change-review | 0 | 1 | no live address (the README says so); local copy: ok | pictures missing |
| demand-response-settlement-desk | 0 | 0 | live: not walked; local copy: ok | pictures missing |
| enclave-identity-threat-desk | 0 | 1 | live: not walked; local copy: ok | pictures missing |
| gated-content-salesforce-sync | 1 | 0 | live: not walked; local copy: ok | pictures missing |
| pod-release-commitments | 0 | 0 | live: not walked; local copy: ok | pictures missing |
| publisher-ad-slot-blocks | 2 | 0 | live: not walked; local copy: ok | pictures missing |
| service-request-decision-desk | 0 | 2 | live: not walked; local copy: ok | pictures missing |
| ticket-to-test-gate | 1 | 1 | live: not walked; local copy: ok | pictures missing |
| upfit-truck-inventory | 0 | 0 | live: not walked; local copy: ok | pictures missing |

`check.py` was run with `--no-net`. Its only faults are that `docs/main.webp` and `docs/after.webp` do not exist, for all ten.

## FALSE

- `projects/publisher-ad-slot-blocks/README.md:43` | FALSE | "The sign-in page, the admin area and remote publishing answer with "forbidden"." (and the headline "The public site has no way in to edit.") | `/wp-login.php`, `/wp-admin/` and `/xmlrpc.php` answer 403, but `/wp-login.php/` with a slash at the end answers 200 with the sign-in form, and `/xmlrpc.php/` answers 405 from WordPress, not 403. The pattern ends in `$` right after `.php` (docker/apache.conf:4). Seen in the `wordpress:php8.3-apache` base image with the project's apache.conf. This is a hole in the app, not only in the text: fix the pattern, or the README has to say it. An editor still needs the random password. The same claim in docs/claims.md:6 is wrong too.
- `projects/publisher-ad-slot-blocks/README.md:40` | FALSE | "An ad of another size would still move the page." | Only a taller ad does. The reserved height is a minimum (plugin/src/slots.php:45), so a smaller ad leaves the page still. Tried in Chromium at 1360 px in the 970x250 slot: 970x400 read 0.011; 970x90 and 300x100 read 0.000. Say "A taller ad". Also in docs/claims.md:3.
- `projects/gated-content-salesforce-sync/README.md:39` | FALSE | "Pressing download again updates one record." | The second press updates nothing. `firstOrCreate` returns the lead that is there, and the sync runs only while its status is pending (app/Http/Controllers/ContentController.php:33 and :40). After a second press the attempts count was still 1 and the update time had not changed. It reuses one record. docs/claims.md repeats the sentence.
- `projects/ticket-to-test-gate/README.md:11` | FALSE | "This app turns each check into a C# test, ..." | Not each. A ticket with a step that matches no rule gets no test and "Stays manual" (src/Gate/Pipeline.cs:63-67). SDK-478 shows it. Lines 36 and 48 of the same README say so.
- `projects/bill-pay-orchestrator/README.md:35` | FALSE | "Balances per account and currency, compared with the providers" | Balances are not compared. `Reconcile` compares the number of paid and unconfirmed payments with the number of provider movements (src/BillPay/Engine.cs:183-195). Line 45 of the same README says "It does not compare amounts."

## VAGUE

- `projects/club-platform-change-review/README.md:24` | VAGUE | "The delta falls to +$497.12, because the database needs a class two sizes smaller." | Only part of the reason. The savings plan takes off another $314.26, and the cache itself adds cost (CostEstimator.php:35 and :47). With the cache alone the figure is +$811.38.
- `projects/enclave-identity-threat-desk/README.md:43` | VAGUE | "Each entry includes the hash of the one before it." | The entry has no such field. Its own hash is worked out over the previous hash (AuditLog.java:12 and :41-44).
- `projects/service-request-decision-desk/README.md:25` | VAGUE | "Press the button that signs it" | The standard asks for the exact name: **Sign Social work review** (web/src/Detail.tsx:36).
- `projects/service-request-decision-desk/README.md:43` | VAGUE | "Code looks for the decision, the service and the word "appeal"" | "appeal" is asked for only when the request is denied (the `Problems` check, Letters.cs:56).
- `projects/ticket-to-test-gate/README.md:11` | VAGUE | "tries hard to prove the test wrong" | Cannot be checked. What the app does is run the test ten times on each of three builds.

All ten: both pictures in each README point to files that are not in the branch, so they show as broken until `docs/main.webp` and `docs/after.webp` are added. I could not compare any picture with its text.

## What was run

- Tests, all passed: bill-pay 10, club 12, demand-response 9 (PostgreSQL 16), enclave 8, gated-content 14 PHP and 4 web, pod-release 6 Java and 1 web, publisher 13 PHP checks and 3 Node, service-request 12 and 1 web, ticket-to-test 26, upfit 17 (in-memory store).
- The letter and truck listing checks were also tried with a stand-in for the model that returns fixed drafts. The limits named in both READMEs are real: "There is no appeal." and an invented heated cab were both accepted.
- Not run: the upfit tests on SQL Server; the projects' Docker images and `docker run` commands as printed (the same steps were run without Docker; a build of the publisher image stopped on this machine's certificate setup); any real model. `gradle test` for enclave passed only through a mirror, because of this session's network.

## What the check should have caught

- "each" is not in its list of absolute words. That would have flagged "each check" (ticket-to-test-gate:11), if the opening lines were read as well as bold claims and rows.
- A table row that contradicts a later sentence: "compared with the providers" against "does not compare amounts" (bill-pay-orchestrator:35 and :45).
- A claims.md line whose evidence does not show its verb: "updates one record" was backed only by seeing the same Salesforce id twice. For "updates", ask for a field that changed.
- "Forbidden" claims: ask for the address with a slash at the end as well.
- "Another size" claims: ask for one smaller and one larger try.

Minutes spent: about 11 by the session's clock.
