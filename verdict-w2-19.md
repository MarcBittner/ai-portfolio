BACK 10

7 of 10 projects have no false line. A browser was used: Chromium walked every Try it step on the live address of all ten projects, each in a fresh session. Reviewed: `claude/readme-batch-w2-19-correct-8tfrcn` at `87ef1046`.

| Project | False lines | Vague lines | Try it | check.py |
|---|---|---|---|---|
| athlete-load-recalc | 0 | 0 | walked: ok | ok (note 1) |
| clinical-release-gate-desk | 0 | 1 | walked: ok | 2 false alarms (note 2) |
| consent-agent-gateway-desk | 0 | 0 | walked: ok | 1 false alarm (note 2) |
| cross-domain-release-guard | 0 | 0 | walked: ok (note 3) | ok (note 1) |
| db2-mainframe-form-retirement | 4 | 0 | walked: ok, on a live address the README says does not exist | 2 real: both pictures missing; 1 false alarm (note 2) |
| pump-history-upload-service | 0 | 0 | walked: ok | ok (note 1) |
| restaurant-books-close | 0 | 0 | walked: ok | ok (note 1) |
| retirement-scenario-record-check | 0 | 1 | walked: ok | ok (note 1) |
| spacetime-track-search | 1 | 1 | walked: ok, except one cell in step 3 | ok (note 1) |
| tax-case-service-layer | 5 | 1 | walked: fails at steps 1, 2 and 5 | ok (note 1) |

1. For all ten, check.py also reports that the GitHub address of the projects CI badge answers 403. This sandbox blocks GitHub pages, so that is not a README fault.
2. The false alarms are examples the text itself explains: `[R11]` and `[R11, R5]`, `DB_PASSWORD=`, `CURRENT DATE - 1 MONTH`.
3. My first walk of cross-domain-release-guard failed at step 4. The script waited too briefly, or another visitor reset the shared data. A second walk with longer waits passed every step.

## Findings

### FALSE

**tax-case-service-layer: the live demo cannot change a case.** The first three findings share one cause. The live host compresses the reply and turns the version tag `"v1"` into `W/"v1"`. The page sends that back, and `IfMatch` (src/CaseService/Program.cs:226-231) accepts only a tag that starts with `v`, so the answer is 428. The same steps pass on a local copy. The better fix is in the code (accept a leading `W/`), not in the text.

- projects/tax-case-service-layer/README.md:22 | FALSE | "The service answers 422, because no signed Form 2848 is on file." | The live page shows 428 IF_MATCH_REQUIRED (Program.cs:230). With `If-Match: "v1"` sent by hand, the live API does answer 422.
- projects/tax-case-service-layer/README.md:23 | FALSE | "The case moves to Investigation." | On the live page the last answer is 428. The form stays "no" and the stage stays Intake (Program.cs:230).
- projects/tax-case-service-layer/README.md:26 | FALSE | "The message is delivered on the third attempt." | On the live page no assignment is made, and the Notifications table stays empty (Program.cs:151, 230).
- projects/tax-case-service-layer/README.md:34 | FALSE | "Each request and the real answer" | The page hides its own reads and the reset (`show: false`, src/CaseService/wwwroot/app.js:35, 66, 70, 144) and keeps only the last 8 entries (app.js:29). After a reset the page had sent 5 requests and listed none. True would be: "The last eight requests you made, with the real answers".
- projects/tax-case-service-layer/README.md:46 | FALSE | "The answers to a refused and an accepted step" | docs/after.webp shows an assignment refused with 428, which is the fault above, and a plain read of the case with 200. No accepted step is in the picture. Both pictures show the version as `W/"v1"`. Retake them after the fix.

**db2-mainframe-form-retirement**

- projects/db2-mainframe-form-retirement/README.md:3 | FALSE | "Live demo: not hosted yet" | https://db2-mainframe-form-retirement-demo.tanglement.dev answers 200 with this app. An invented name on the same domain answers 404. All five steps gave the results the README names.
- projects/db2-mainframe-form-retirement/README.md:14 | FALSE | "not hosted yet, run it locally" | Same as line 3. Step 1 (line 22, "Start the app as shown under Run it") should then change to opening the page.
- projects/db2-mainframe-form-retirement/README.md:18 | FALSE | "The readiness page with the data check blocked" | docs/main.webp is not on the branch or on main, and its address answers 404. Readers see a broken picture.
- projects/db2-mainframe-form-retirement/README.md:45 | FALSE | "The voucher form with a refused approval" | docs/after.webp is missing in the same way. Only docs/screenshot.png exists.

**spacetime-track-search**

- projects/spacetime-track-search/README.md:23 | FALSE | "Five rows show the time, records read and memory of each layout" | The Boost R-tree row says "not reported" under Records read (src/engine.hpp:324, web/index.html). The README's own second picture shows it. True would be: "records read for four of them".

### VAGUE

- projects/clinical-release-gate-desk/README.md:40 | VAGUE | "A wrong kind of value is caught only for rules that compare numbers." | Only "at least" and "at most" rules catch it (R2, R3, R15). R5 compares `phi_log_findings` with the number 0, and the text "none" there gave BLOCK on the live page, not needs info (src/ReleaseGate.Api/Core.cs:42).
- projects/retirement-scenario-record-check/README.md:13 | VAGUE | "shows what each item is worth a month" | The temporary time item of employee 101266 shows no amount (src/Planner.Api/RecordCheck.cs:65-69). "Each item you can fix" would be exact.
- projects/spacetime-track-search/README.md:86 | VAGUE | "the five layouts must agree on 100 random boxes" | 98 boxes are random. The first box of each of the two runs is the whole range (tests/engine_test.cpp:29).
- projects/tax-case-service-layer/README.md:41 | VAGUE | "The person refused must reload and redo the change by hand." | The page reloads the case by itself after each write (src/CaseService/wwwroot/app.js, `write`). Only a direct API caller must reload.

The first three lines of all ten READMEs can be understood by a non-engineer.

**Earlier verdict:** the branch `readme-verdict/w2-19` already held a verdict of BACK 12 on the older commit `87fb5b51`. All 12 lines it called false have been reworded and are true now. That branch was left as it was, so this verdict is on `claude/readme-batch-w2-19-review-vm0piq`.

Not counted, because it is not in a README: `docs/claims.md` still calls the pictures "pending" in all ten projects, though nine have them. The nine that link a live demo say it could not be reached. It can.

## What was run

- **Tests:** the test suites of all ten projects pass (.NET, Gradle, Rails, C++, Vitest).
- **Start:** all ten apps started locally with the README's start command and answered 200. I built in a copy and used other ports and database names, so the blocks were not pasted word for word. The package server limited downloads at first, so the Gradle builds needed retries.
- **Pictures:** I looked at all 18 existing pictures. They are real screens with data and match their text, except the tax picture above.
- **Not run:** Docker builds. The clinical desk's optional model explanation was not requested on the live page.

## False statements the check should have caught

1. **"Not hosted yet" (db2, lines 3 and 14).** When a README says this, request `<name>-demo.tanglement.dev` and the known `.ai` forms, and fail on a 200.
2. **Live steps (tax, lines 22, 23 and 26).** An address that answers 200 proves little. For each status code named in Try it, send that request to the live address with `Accept-Encoding: gzip`, as a browser does, and compare the code.
3. **"Each" (tax line 34, spacetime line 23).** The rule for absolute words lists every, any, all, always, never, cannot and nothing, but not "each". Add "each" and "of each", and include Try it lines.
4. **Missing pictures (db2, lines 18 and 45).** The check does report these. The branch was handed over anyway, so make it a hard stop.
5. **Fewer false alarms.** Treat a 403 from GitHub as "not checked", and let `docs/claims.md` mark a code word as an example. Also fail when claims.md says "pending" for a picture that exists.

Minutes spent: 23.
