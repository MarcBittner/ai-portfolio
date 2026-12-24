# Claims

Runs were made on a local copy with the commands under Run it. A Chromium browser did the page steps. A stand-in on `LOCAL_MODEL_URL`, whose reply was typed by hand, played the local model.

- "**The people who use it are kept apart from the people who pay.**" | src/plan.ts:29, src/plan.ts:36, src/plan.ts:71 | The dashboard, asked for by the buyer alone, stood last with "0.0 value per point" and "No end user has asked for this". `npm test` content (run directly) checks the zero score.
- "**Promised work goes first, and a slip is visible.**" | src/plan.ts:51, src/plan.ts:61, src/plan.ts:86 | The authorization package stood second, above items with a higher score. At 4 points a week the page showed week 4 for a week 3 date and week 5 for a week 4 date, both at risk.
- "**A stage needs its own proof.**" | src/lifecycle.ts:18, src/lifecycle.ts:22 | Moving to demo was held without a run. Attempt to break it: the single letter "x" let it through, which is the stated limit. Production was then held for the official's decision.
- "**The order has a stated reason.**" | src/plan.ts:79, src/plan.ts:59 | Each of the six rows showed "needed for a week N commitment" or "N value per point". Sorting has a fixed tie-break, and `BACKLOG.md` came out identical when written again.
- "The quote joins a step of the shift, and "Tech order page lookup by job card" moves from fifth to third place." | web/main.tsx:58, src/plan.ts:62 | Page run: 4.4 value per point before, 15.6 after; place 5, then place 3.
- "**Tests:** 12 tests cover the order, the dates, the gates, the role guess, the fallback and bad input." | tests/core.test.ts:11, tests/server.test.ts:16 | `node --test dist/tests/*`: 12 tests, 12 pass, on Node 22.24 and Node 20.20.
- "The tests are started directly because `npm test` hands Node a folder, which current Node 22 refuses." | package.json:11 | `npm test` on Node 22.24: "Cannot find module .../dist/tests", 1 fail.
- "Shows the backlog as Markdown text on the page" | web/main.tsx:189, src/server.ts:58 | Page run: **Show BACKLOG.md** sent `POST /api/backlog` and showed the text on the page; no download started.
- "Press **Show BACKLOG.md** to see the same list as Markdown text, ready to copy." | web/main.tsx:190 | Same page run: six items in the order of the backlog.
- "P -->|quote| H" | web/main.tsx:56, src/server.ts:48 | Page run: **Who said this?** sent `POST /api/classify`, and the server's answer said `by: rules`.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.
- A real local model: only the stand-in. It was believed when it answered with one of the four roles, right or wrong; "a general" and an error fell back to the rules.

## Pictures

Pending: `main.webp` and `after.webp`. The old pictures in `docs` are no longer linked.

## Unsure

None.
