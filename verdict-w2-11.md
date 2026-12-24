BACK 10

3 of 10 projects have no false line: ai-search-visibility-audit, article-vitals-release-desk and closet-configurator. A browser was used: Chromium, on local copies of all ten apps. The live addresses are refused from this machine (proxy 403), so no live demo was opened.

Commit reviewed: 477dcdcaa58150c11140e90d19bddb1df3875f09. It changes 20 files: the README.md and docs/claims.md of the ten projects.

| project | false lines | vague lines | Try it | check |
| --- | --- | --- | --- | --- |
| agent-integration-recipes | 1 | 1 | live: Try it not walked; local copy: ok | 2 pictures missing |
| ai-search-visibility-audit | 0 | 2 | live: Try it not walked; local copy: ok | 2 pictures missing |
| article-vitals-release-desk | 0 | 2 | live: Try it not walked; local copy: ok | 2 pictures missing |
| catalog-request-workbench | 1 | 1 | live: Try it not walked; local copy: ok | 2 pictures missing |
| closet-configurator | 0 | 0 | live: Try it not walked; local copy: ok | 2 pictures missing |
| growth-reporting-hub | 1 | 0 | live: Try it not walked; local copy: fails at step 2, other steps ok | 2 pictures missing |
| internal-app-release-desk | 1 | 0 | live: Try it not walked; local copy: ok | 2 pictures missing |
| lease-integration-fraud-desk | 1 | 0 | live: Try it not walked; local copy: ok | 2 pictures missing |
| purchase-to-share-investing | 3 | 0 | live: Try it not walked; local copy: ok | 2 pictures missing |
| tenant-change-gate | 2 | 2 | live: Try it not walked; local copy: ok | 2 pictures missing |

**Check.** Run with `--no-net`, because this network refuses many of the linked sites. The only faults are `docs/main.webp` and `docs/after.webp`, which do not exist in any of the ten. Each claims.md says they are still to be made. With `--pictures-pending` all ten say ok. The missing pictures are not counted as false lines, but the pictures, their alt text against the screen, their size, and the external links are unreviewed.

**Run it and tests.** `npm ci` works for the eight projects that use it (tried without install scripts; the apps themselves were built after `npm install`). Typecheck, build, test and start work for every project that has them. All tests pass, and every test count in the READMEs is right. internal-app-release-desk (10), lease-integration-fraud-desk (10) and purchase-to-share-investing (11) were run against a real PostgreSQL 16 or MongoDB 9.

## FALSE

- projects/agent-integration-recipes/README.md:36 | FALSE | "Four notes written from those counts" | "Those counts" are runs, copies and faults for each recipe (line 35). Three notes come from them. The fourth, "most requested use case with no recipe", is counted from requests that matched no recipe, which are not in that table (src/insights.ts:32-40; seen on the page).
- projects/catalog-request-workbench/README.md:62 | FALSE | "Service desk scripts in `app/`, run through `node:vm`" | The two scripts in app/client_scripts/ run in the browser through `new Function`, not node:vm (public/main.js:46-49).
- projects/growth-reporting-hub/README.md:25 | FALSE | "Tick **hide revenue and ROAS**, press **Create share link** ... says "hidden" in both columns" | The box is already ticked when the page opens (web/main.tsx:66). A click unticks it, and the shared page then shows the real numbers, for example Google $31,186 and 1.71. Both cases were run. Fix: "Leave ... ticked".
- projects/internal-app-release-desk/README.md:41 | FALSE | "It reads the syntax tree and names the file and line." | Only .ts and .tsx files go through the syntax tree. SQL is read with text patterns and package.json as JSON (src/server/audit.ts:124-167). "No tests" and "No README" name no file or line (audit.ts:180-181; seen on the page).
- projects/lease-integration-fraud-desk/README.md:43 | FALSE | "A missing field sends the delivery to the dead letters with the field named." | Several fields may be missing with no error: documents, producer, modified, gross, deductions and net, and the same ones in feed B (src/feeds.ts:35-41, 59-65). Tried on /api/ingest: a feed-a delivery without `documents` came back "accepted", verdict "clear". One with `gross`, `producer` and `modified` renamed, and a wrong net pay, was also accepted, and the arithmetic and editor checks said nothing. The limit on that line covers only the pipe-delimited feed.
- projects/purchase-to-share-investing/README.md:11-12 | FALSE | "This app turns each card purchase into a small stock buy" | Not each one. Corner Bakery, a button on the page, shows "Not invested ... has no public stock" (server/catalog.ts:14, server/pipeline.ts:83). Paused shops and purchases over the monthly limit are not bought either. The page itself says "at a listed brand". The README does not mention the bakery.
- projects/purchase-to-share-investing/README.md:33 | FALSE | "Each purchase with its result and the reason" | Activity shows only the newest 6 (web/src/Phone.tsx:42). Older ones drop off, as seen after a few payments.
- projects/purchase-to-share-investing/README.md:38 | FALSE | "What the server did \| The steps for a purchase, and broker orders against the ledger" | Broker orders against the ledger are in the card "2. Break the broker" (web/src/Server.tsx:31-44). "3. What the server did" holds only the steps, for the newest 4 purchases (Server.tsx:68-80).
- projects/tenant-change-gate/README.md:40 | FALSE | "CONTRACT drops the old data" | True for M-014 only. For M-015, the other change on the board, CONTRACT sets a column to NOT NULL and drops nothing (src/domain.ts:76; the SQL is on the page).
- projects/tenant-change-gate/README.md:42 | FALSE | "The change check reads its rules from the documents on screen." | Two blocking rules, UNKNOWN_RFC and UNKNOWN_RUNBOOK, are written in code (src/engine.ts:35-36). Typing RFC-999 gives "UNKNOWN_RFC [BLOCK] ... See RFC-012", but RFC-012 holds no such rule (src/domain.ts:99-105). The limit mentions only the rollout rules as being in code.

## VAGUE

- projects/agent-integration-recipes/README.md:90 | VAGUE | "when a model gives an answer that fits no recipe, the page still says "no model answered"" | Not when the model answers "none": the page then credits the language model (src/pick.ts:34). Say "an answer that is neither a recipe nor none".
- projects/ai-search-visibility-audit/README.md:9 | VAGUE | "a shop's site is often left out of the answer" | Nothing in the project backs "often"; its citations are invented.
- projects/ai-search-visibility-audit/README.md:79 | VAGUE | "The text you paste is checked and sent back" | True for robots.txt. For JSON-LD only the problems come back (src/server.js:38).
- projects/article-vitals-release-desk/README.md:15 | VAGUE | "Live demo: article-vitals-release-desk-demo.tanglement.dev" | Unverified. The project's own claims.md calls this address a guess, and it is in neither catalog.json nor scripts/live-urls.json. Open it before merging: if it does not answer, this line and the badge on line 3 are false.
- projects/article-vitals-release-desk/README.md:87 | VAGUE | "one sample a minute for each page type, from 05:00 to 11:30" | After a release is undone, the samples run on to 12:30 (components/Desk.tsx:23-24; the page clock moves to 12:30).
- projects/catalog-request-workbench/README.md:34 | VAGUE | "The source of each script" | The screen lists 11 scripts. The slow report script is missing there (src/app.js:9-21) and is shown only on Slow report.
- projects/tenant-change-gate/README.md:12 | VAGUE | "refuses the unsafe steps" | Line 40 admits that a rollback in a bad order is accepted. Say which steps.
- projects/tenant-change-gate/README.md:34 | VAGUE | "the document behind each finding" | For the two rules written in code, the document named does not hold the rule (see line 42 above).

Outside the READMEs: catalog-request-workbench/package.json says MIT, while its LICENSE file says all rights reserved. The badge follows LICENSE.

## What the check could catch

Most of the ten need a reader who opens the code. These could be tested or flagged by a script:

1. **"Tick X" on a box that starts ticked** (growth-reporting-hub:25). For every "Tick" or "Untick" in Try it, look for that label in the page code and warn when its start value already matches.
2. **"each", "every" and "all" without a claims.md line** (purchase-to-share-investing:11 and 33, catalog-request-workbench:34, tenant-change-gate:34). Treat "each" as an absolute word, in tables and in the opening too.
3. **Lists cut short in the page** (purchase-to-share-investing:33 and 38). Print each `.slice(0, N)` in the page code as a hint beside the screen table.
4. **claims.md contradicting its README.** The words "guess" (article-vitals-release-desk:15) and the M-015 exception to CONTRACT (tenant-change-gate:40) are both in claims.md. Fail on "is a guess", "not checked" or "unverified", and make a stated exception appear in the README line.
5. **Live address in no list** (article-vitals-release-desk:15). Compare it with catalog.json and scripts/live-urls.json.

Minutes spent: 10.
