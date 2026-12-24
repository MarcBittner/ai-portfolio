# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium. It used a local PostgreSQL 16. The model was a stand-in server that returned replies chosen to pass or to break the checks.

- "Listed kinds of secrets are removed first. Private keys in hex, web addresses of three node services with an API key, phrases labelled mnemonic or seed, and some API keys are cut before the search, the model and the saved text. The limit: these are four patterns. A password in plain words and a websocket address with a key got through in tests, and transaction hashes are cut too." | src/server/app.ts:95 | local: the sample key shows as removed in the steps, in the prompt at the stand-in, and in the saved description and internal notes. Broken on purpose: a password and an xprv key stayed, the stated limit
- "One client's findings stay out of another client's draft. The model is given past titles and fixes from the same client only. The limit: the researcher still sees other clients' titles, marked as reference only." | src/server/assist.ts:77 | local: the prompt at the stand-in held only the Fee setter finding of the same client. npm test: keeps other clients out of the prompt
- "A draft must name a contract and a function from the notes. A reply about a `mint` function that was not in the notes was dropped, and fixed rules wrote the draft. The limit: part of a name is enough, so `draw` passes where the notes say `withdraw()`. The description is not checked." | src/server/assist.ts:58 | stand-in reply naming mint: function mint is not in the notes, rules draft used. Broken on purpose: an invented sentence in the description passed, the stated limit
- "The author does not publish. The server refuses it, and a reviewer has to do it. The limit: there is no sign-in, so one visitor can play both roles." | src/server/rules.ts:32 | npm test: never lets the author publish. Local: publish as Researcher gave 403
- "Clients see published findings, without internal notes. The server leaves out drafts, notes and other clients' findings. The limit: the demo trusts the role a visitor picks." | src/server/app.ts:47 | npm test: shows a client only its own published findings, without internal notes. Local: a client asking for a draft got 404
- "The four steps show it removed, and three similar past findings, one of them from this client." | src/server/assist.ts:71 | local: 3 similar, 1 from this client
- "The finding is resolved, and its history lists five actions." | src/web/FindingView.tsx:49 | local: created, submit, publish, submit fix, retest pass
- "Tests: without `DATABASE_URL`, the four API tests are skipped." | test/api.test.ts:21 | npm test without DATABASE_URL: 6 passed, 4 skipped
- "Reset sample data restores the five sample findings." | src/server/seed.ts:6 | read: five rows, truncate and insert. Local: pressed before each walk
- "Vitest, 10 tests" | test/rules.test.ts:9 | npm test with DATABASE_URL: 10 passed

## Not run

- The live address, and so a real model. The steps were walked locally with a stand-in model and once with none.
- The Dockerfile, which starts its own PostgreSQL 15: no Docker daemon here.
- Two people changing one finding at the same moment. The status check was read, not raced.

## Pictures

- `docs/main.webp`: taken from the live page on 2026-12-24.

## Unsure

- No sentence is left open.
