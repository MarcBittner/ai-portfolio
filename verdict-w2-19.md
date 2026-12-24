BACK 12

1 of 10 projects has no false line (cross-domain-release-guard). A browser was used, but only on local copies. The live addresses are refused by this network.

Read at commit `87fb5b5105c272d5e6c08323640274fd3353d23c`.

| Project | False lines | Vague lines | Try it on the live address | Same steps on a local copy | Check |
|---|---|---|---|---|---|
| cross-domain-release-guard | 0 | 1 | not walked | ok | 2 pictures missing |
| pump-history-upload-service | 1 | 1 | not walked | ok | 2 pictures missing |
| clinical-release-gate-desk | 1 | 3 | not walked | ok | 2 pictures missing |
| retirement-scenario-record-check | 1 | 1 | not walked | ok | 2 pictures missing |
| consent-agent-gateway-desk | 3 | 3 | not walked | fails at step 4 | 2 pictures missing |
| spacetime-track-search | 1 | 0 | not walked | ok | 2 pictures missing |
| db2-mainframe-form-retirement | 2 | 0 | not walked (not hosted) | ok | 2 pictures missing |
| restaurant-books-close | 1 | 0 | not walked | ok | 2 pictures missing |
| athlete-load-recalc | 1 | 0 | not walked | ok | 2 pictures missing |
| tax-case-service-layer | 1 | 2 | not walked | ok | 2 pictures missing |

The check was also run with the address test on. It then reports most outside links as failing, because this network refuses those hosts. That says nothing about the links.

## FALSE

Each one was confirmed by running the project, except spacetime-track-search, which was read in the code.

1. `projects/pump-history-upload-service/README.md:85` | FALSE | "there is no sign-in and no access log" | The service writes each request to its console log, patient id included: "Request starting HTTP/1.1 GET http://127.0.0.1:8101/api/patients/patient-101/report". There are no log settings to stop it (`src/PumpHistory.Api/Program.cs:63`, no `appsettings.json`). It does not record who asked, which may be what was meant.
2. `projects/clinical-release-gate-desk/README.md:41` | FALSE | "A reply is marked "rejected" if it names no rule, or names one that did not fail." | Only rule ids in square brackets are read (`src/ReleaseGate.Api/Core.cs:95`). With R11 as the only failed rule, a test gateway answered "PASS. R5 did not hold and R2 is broken [R11]." It was marked valid.
3. `projects/retirement-scenario-record-check/README.md:41` | FALSE | "A bad line in the old record is refused. The parser names the line number instead of guessing. It checks codes, dates and numbers" | The deposit code is not checked. Any letter other than Y is read as "not paid" (`src/Planner.Api/LegacyExtract.cs:46`). Two lines with code Q were accepted, with no error.
4. `projects/consent-agent-gateway-desk/README.md:25` | FALSE | "Choose the privacy agent and run **Delete subject sub_1042**. It is denied until you tick the box for human approval and run it again." | Clicking the sample puts the agent back to the one used before, because the link carries the old agent (`app/views/agent/show.html.erb:4`). The delete then runs as the release agent. It is denied for a missing scope, and is still denied with the box ticked. It works only if the agent is chosen after the sample is clicked.
5. `projects/consent-agent-gateway-desk/README.md:45` | FALSE | "The scan stops keys and card numbers. ... It misses an email spelled out in words, and a password with no equals sign or colon." | It also lets through `AWS_SECRET_ACCESS_KEY=...`, `DB_PASSWORD=...`, `OPENAI_API_KEY=sk-...`, `ghp_...` and `password: hunter2`. The word match fails after an underscore, short values are skipped, and AKIA ids are the only key format it knows (`lib/sensitive_guard.rb:6-7`).
6. `projects/consent-agent-gateway-desk/README.md:92` | FALSE | "It blocks keys and card numbers" | Same cause. `bin/guard` ended with code 0 on an AWS secret key.
7. `projects/spacetime-track-search/README.md:40` | FALSE | "The page compares each one with a plain read of the records, by count and checksum." | The page's yes or no comes from the checksum alone. The count is only shown (`src/main.cpp:180`, `src/main.cpp:192`). The test program compares both. All five rows did agree in the runs.
8. `projects/db2-mainframe-form-retirement/README.md:41` | FALSE | "A `MERGE` or a date sum it does not know comes back unchanged with nothing flagged." | `CURRENT DATE - 1 MONTH` comes back changed, to `CAST(SYSDATETIME() AS date) - 1 MONTH`, which is not valid T-SQL (`src/CutoverDesk/Domain/Db2Converter.cs:15`). Nothing is flagged. The `MERGE` part is true. `docs/claims.md:6` makes the same mistake.
9. `projects/db2-mainframe-form-retirement/README.md:81` | FALSE | "tax IDs are masked on the pages and in the audit trail" | The Voucher form opens with a full tax ID, 000481516, in its field (`src/CutoverDesk/Views/Home/Form.cshtml:29`, `src/CutoverDesk/Controllers/HomeController.cs:40`). Saved vouchers and the audit trail are masked.
10. `projects/restaurant-books-close/README.md:43` | FALSE | "Order of arrival does not matter." | The same three records gave two results. Payouts of $9,640.00 and $9,600.00, then a $9,600.00 deposit: exact match, no short payout. With the deposit sent before the second payout, the first payout is booked as $40.00 short and the second stays open. A short match is taken at once and not looked at again (`src/main/kotlin/books/Books.kt:221-240`).
11. `projects/athlete-load-recalc/README.md:40` | FALSE | "a wrong value written straight into that column stays until someone runs the comparison" | The comparison counts differences and repairs nothing (`src/main/java/demo/load/Migration.java:63`). After two runs the wrong value was still there. It also reads only the last 28 days on the new path, so a wrong value from November was not noticed at all.
12. `projects/tax-case-service-layer/README.md:86` | FALSE | "**Errors:** each has a code, a list of broken rules and a trace id." | A request with a malformed body gets a 400 with an empty body when started as the README says. An unknown address gets an empty 404. Both carry only a trace id header. The handler that should answer (`src/CaseService/Program.cs:20`) is not reached.

## VAGUE

1. `projects/cross-domain-release-guard/README.md:41` | VAGUE | "Editing the audit trail breaks its chain." | The hashes use no key. Someone who edits an entry and works out the later hashes again also passes. The README names only cutting off the newest entries (`src/main/java/guard/AuditEntry.java:32`, `Desk.java:89`). Read in the code, not run.
2. `projects/pump-history-upload-service/README.md:35` | VAGUE | "insulin units" | The report shows bolus insulin only (`src/PumpHistory.Api/wwwroot/app.js:33`).
3. `projects/clinical-release-gate-desk/README.md:84` | VAGUE | "the failed rules with their values go to the gateway" | The case title and the verdict go too (`src/ReleaseGate.Api/Core.cs:89`).
4. `projects/clinical-release-gate-desk/README.md:86` | VAGUE | "written by hand" | Nothing in the project can show this.
5. `projects/clinical-release-gate-desk/README.md:87` | VAGUE | "the pages" | The app has one page.
6. `projects/retirement-scenario-record-check/README.md:39` | VAGUE | "while an item is open" | Only items marked as blocking stop a filing (`src/Planner.Api/Program.cs:79`).
7. `projects/consent-agent-gateway-desk/README.md:24` | VAGUE | "Choose **External assistant (Claude, read only)** and run **Export the records for sub_1042**." | Same fault as step 4. The sample click puts the release agent back. The export is still denied, so the step looks right, but another agent was tested.
8. `projects/consent-agent-gateway-desk/README.md:42` | VAGUE | "A plan with a bad step is dropped whole." | A model plan with the unknown region `US-NY` was kept. That step failed, and the later draft and publish steps still ran (`app/services/planner.rb:24`).
9. `projects/consent-agent-gateway-desk/README.md:43` | VAGUE | "The gate does not judge other choices" | The gate also has checks for an empty banner text, an unknown mode and an opt-in region that starts with advertising on (`app/services/publish_gate.rb:4-13`). The drafting tool already refuses an empty text, so a visitor is unlikely to see the difference.
10. `projects/tax-case-service-layer/README.md:41` | VAGUE | "Each change names the version it started from." | Case edits and assignments do. Notes and phone calls do not (`src/CaseService/Program.cs:69`, `src/CaseService/Program.cs:90`).
11. `projects/tax-case-service-layer/README.md:42` | VAGUE | "A repeated request adds nothing." | It adds no second note or call, but it does add a "replayed" row to the audit trail (`src/CaseService/Store.cs:121`).

## For all ten

- **Pictures:** `docs/main.webp` and `docs/after.webp` do not exist in any of the ten folders, so both pictures in each README are broken. No picture could be judged.
- **Live addresses:** nine READMEs link another host than `scripts/live-urls.json`. For example, athlete-load-recalc links `athlete-load-recalc-demo.tanglement.dev`, and the list says `athlete-load-recalc.demo.tanglement.ai`. Neither can be opened from here, so which one is right is not known. These are not counted as false.
- **db2-mainframe-form-retirement:** line 14 says "not hosted yet" where the standard asks for a live address. The project is not in the live address list, so the line is true.
- **First three lines:** a reader who is not an engineer can follow them in all ten.
- **Files changed:** the five batch commits touch only `README.md` and `docs/claims.md`. The branch also holds ten commits of other work that are not on main, with changes outside these ten folders.

## Tests and Run it

- The tests pass in all ten: cross-domain 18, pump 13, clinical 17, retirement 23 and 3 web, consent 15, db2 7, restaurant 11 and 2 web, athlete 10, tax 11, and the spacetime test program.
- All ten apps started and answered. The commands were the README's, with other ports and database names. The two Java apps were started from their built jar, and retirement's page was built beforehand.
- The Java and Kotlin builds needed a local copy of the public package server, because downloads through this network failed about half the time. That is not a fault of the READMEs.
- Not run: the Docker builds, and a real model. The model steps used a small fake gateway.

## What the check should have caught

- **False lines:** none of the 12. Each needs the code or a run to judge, and the check compares text. Five of the claims are listed as checked in `docs/claims.md`, but the test there was too narrow or misread: clinical 41, retirement 41, consent 45, db2 41 and restaurant 43.
- **Address mismatch:** the check could compare the live address with `scripts/live-urls.json`. That would have shown the nine differences.

Minutes spent: 17
