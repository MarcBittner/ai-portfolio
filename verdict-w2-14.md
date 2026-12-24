BACK 8

3 of the 10 projects have no false line: fusion-interface-recovery-desk, headless-content-unstuck-desk and service-request-automation-desk. Reviewed at commit bacecd8.

A browser (Chromium) was used, but only on local copies of the apps. This session's network refuses the live addresses, so **Try it was not walked on any live app**. As a substitute I ran each app from the branch and walked its steps there; every step gave what the README says. Model claims were tested against a stand-in model that returns replies I wrote, not a real one.

| Project | False lines | Vague lines | Try it (live) | Try it (local copy) | Check |
|---|---|---|---|---|---|
| audit-findings-desk | 2 | 0 | not walked | ok | pictures missing |
| authoritative-multiplayer-sync-lab | 1 | 2 | not walked | ok | pictures missing |
| client-document-request-tracker | 1 | 1 | not walked | ok | pictures missing |
| emergency-alert-brief | 1 | 1 | not walked | ok | pictures missing |
| fusion-interface-recovery-desk | 0 | 0 | not walked | ok | pictures missing |
| headless-content-unstuck-desk | 0 | 2 | not walked | ok | pictures missing |
| lab-notebook-record-api | 1 | 1 | not walked | ok (Node 20) | pictures missing |
| salon-checkout-payments-ai-ts | 1 | 1 | not walked | ok | pictures missing |
| service-request-automation-desk | 0 | 1 | not walked | ok | pictures missing |
| visit-sync-slice-board | 1 | 1 | not walked | ok | pictures missing |

"Pictures missing": `docs/main.webp` and `docs/after.webp` do not exist in any of the ten, so those image links are dead and no picture could be reviewed. The check also failed on web addresses, but this network blocks them, so that says nothing about the links. It reported nothing else.

## Findings

FALSE

- projects/audit-findings-desk/README.md:41 | FALSE | "addresses of four node services with an API key, labelled recovery phrases" | src/server/redact.ts:4 lists four domains but three services (two domains belong to Alchemy). It only matches http and https, so a `wss://` Infura address with a key stayed in the text. src/server/redact.ts:5 knows the labels mnemonic, seed and seed phrase; 12 words after `recovery phrase:` also stayed. Both were run.
- projects/audit-findings-desk/README.md:43 | FALSE | "A draft must name a contract and a function from the notes." | src/server/assist.ts:57-58 looks for a piece of text, not a whole name. With notes that only mention `withdraw()`, a model draft about an invented `draw` function was accepted. The stated limit covers only the description.
- projects/authoritative-multiplayer-sync-lab/README.md:39 | FALSE | "The player's guess ends where the server says." | Preset "Good connection" with a drop at tick 200 for 100 ticks: the page shows "Predicted position converges to server: no" (src/sync.ts:191). It also fails rarely without a drop: 4 of 2,000 runs at 600 ms delay, 200 ms jitter and 30% loss. The limit does not name either case.
- projects/client-document-request-tracker/README.md:43 | FALSE | "An opening with a digit, a greeting or a word such as fee is replaced by the standard one." | src/assist.ts:36 only knows dear, hi, hello and subject at the start. "Good morning Dana, ..." and "Hey Dana, ..." were both accepted, so the reminder greets twice.
- projects/emergency-alert-brief/README.md:40 | FALSE | "With `no fire` in the message, a fact that says fire is dropped with the reason." | src/extract.ts:92 tests the quote, not the message. For sample alert F1 ("... by the old bridge, nobody hurt, no fire", src/data.ts:14) the fact type = fire with the quote `old bridge` was accepted. So were smoke with the quote `no fire` and bleeding with the quote `nobody hurt`. Line 39 describes the `old bridge` case itself, so the two lines disagree.
- projects/lab-notebook-record-api/README.md:24 | FALSE | "The page sends 12 attacks to fresh copies of the API" | The page sends one request (public/index.html:70). The server runs the 12 attacks (src/review.js:66 and 136). Suggested: "The server runs 12 attacks against fresh copies of the API".
- projects/salon-checkout-payments-ai-ts/README.md:41 | FALSE | "phone numbers in common formats are removed from the question first" | src/ai.ts:30 allows one separator character between groups. `(555) 123-4567`, a very common way to write a number, reached the stand-in model unchanged; `555 123 4567` was removed.
- projects/visit-sync-slice-board/README.md:69 | FALSE | "`node:test`, 6 tests against the HTTP API" | Four tests use HTTP. The first two call the rules directly (test/api.test.ts:26 and 32). docs/claims.md:16 repeats the line.

VAGUE

- projects/authoritative-multiplayer-sync-lab/README.md:31 | VAGUE | "draws four paths on a map" | Only three when no speed hacker is present, which is so in 3 of the 5 presets (src/sync.ts:168).
- projects/authoritative-multiplayer-sync-lab/README.md:41 | VAGUE | "Within the grace window the client gets the changes since its last confirmed update." | The server keeps 128 ticks of history (src/sync.ts:154). After a longer drop inside a larger grace window, the code sends a full update instead (src/sync.ts:157). From reading the code; the page does not show which kind was sent.
- projects/client-document-request-tracker/README.md:41 | VAGUE | "Company, months, date and signature are checked the same way" | The company is only checked when the file has a line starting "Company:" (src/match.ts:35). The limit does not say so.
- projects/emergency-alert-brief/README.md:24 | VAGUE | "keep the crash selected" | After step 2 the creek card is the one selected in the queue. The text means the list beside the box; say so.
- projects/headless-content-unstuck-desk/README.md:35 | VAGUE | "The request or component map with your settings in it" | The sample drops `post.author` and prints `locale` instead of the chosen language (lib/reply.ts:12-13), and it leaves out the `cv` setting.
- projects/headless-content-unstuck-desk/README.md:41 | VAGUE | "Fixed means that the page shows it." | The stale-content question also needs `cv` set to latest (lib/tickets.ts:93). With draft version and preview token, the page shows the winter headline but still says "Still broken".
- projects/lab-notebook-record-api/README.md:21 | VAGUE | "The third gets a 409, and the second edit is kept." | The kept change is button 2, the first edit. The second edit is the refused one. Suggested: "and the change from button 2 is kept".
- projects/salon-checkout-payments-ai-ts/README.md:39 | VAGUE | "Digits in a reply must match the computed facts." | src/ai.ts:67 checks that a number occurs in the facts, not what it means. "Staff 11 colorists at 16:00" and "15 percent off" (from the 16:15 slot) were both accepted. The limit names only numbers written as words.
- projects/service-request-automation-desk/README.md:42 | VAGUE | "they have not been run on the real platform" | A reader is not told which platform; the only hint is the folder name `servicenow/`.
- projects/visit-sync-slice-board/README.md:33 | VAGUE | "The four slices with their stage and promised date" | The fourth card shows "No date until we know more" (web/app.tsx:131).

## Not a README line, but worth knowing

- The four batch commits change only README.md and docs/claims.md. The branch also carries six older commits with code in five other projects. Four of those projects match main; cache-readiness does not. Merge the README commits alone, or look at cache-readiness first.
- Some READMEs give a `-demo.tanglement.dev` address while catalog.json lists `<name>.demo.tanglement.ai`: audit-findings-desk, fusion-interface-recovery-desk, headless-content-unstuck-desk and visit-sync-slice-board differ this way, and salon-checkout-payments-ai-ts and service-request-automation-desk have no catalog entry under their name. I could not test which address works.
- The test commands in all ten READMEs ran as written and passed. lab-notebook-record-api fails on Node 22 and passes on Node 20, as its README says. The Docker builds were not run.

## What the check should have caught

1. visit-sync-slice-board:69. When a line says "N tests against the HTTP API", count the tests that really make a request.
2. audit-findings-desk:41. When a line gives a count of listed things, ask for the list in docs/claims.md. Four domains are not four services.
3. The filter claims (audit-findings-desk:41 and 43, client-document-request-tracker:43, emergency-alert-brief:40, salon-checkout-payments-ai-ts:41). Require one tested input that gets through for each "is removed", "is replaced", "is dropped" or "must" in a bold claim, and compare it with the stated limit. This one rule covers five of the eight.
4. authoritative-multiplayer-sync-lab:39. "Ends", "always" and "never" claims about a simulation need a run at the extreme settings the page allows.
5. lab-notebook-record-api:24. "The page sends" can be compared with the requests in the page's own code.
6. Report "address blocked by this network" apart from "address is dead", and "picture still to come" apart from "picture link is wrong".

Minutes spent: 8
