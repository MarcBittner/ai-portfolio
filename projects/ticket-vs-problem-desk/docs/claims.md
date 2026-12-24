# Claims

Runs were made on a local copy with the commands under Run it, with and without a stand-in gateway on `LLM_GATEWAY_URL` whose reply was typed by hand. A Chromium browser did the page steps.

- "**The model files notes and does not touch the numbers.**" | src/sorter.ts:60, src/discovery.ts:89, web/main.tsx:35 | A sorted note was added to the notes list. The page's figures are set only by the two number fields (web/main.tsx:42).
- "**The model has to quote the note.**" | src/sorter.ts:30 | Stand-in replies: a true quote was accepted; "customers phone", which the note does not hold, and the problem "theft" were refused. Attempt to break it: status-calls with the true quote "a filter" was accepted, which is the stated limit.
- "**The page says who sorted the note.**" | web/main.tsx:92, src/sorter.ts:67 | Without a gateway: "Sorted by: Keyword rules (no model). Model unavailable." With it, the stand-in's own label.
- "**It works without a model.**" | src/sorter.ts:74, src/server.ts:44 | No gateway, and a gateway answering 500: keyword rules filed the note under wrong part returns. Of 31 notes sent within a minute, 20 reached the gateway.
- "Status calls cost 4.0 hours a week, 12% of the lost time." | src/discovery.ts:87, src/discovery.ts:35 | Page run, first lines.
- "The largest problem costs 14.6 hours." | src/discovery.ts:37 | Page run, first lines.
- "**Tests:** nine tests cover the ranking, the recommendation, the memo, the release bar, the checks on model answers and the server." | tests/discovery.test.ts:5, tests/server.test.ts:11 | `npm test`: 9 tests, 9 pass.
- "Six invented quotes, plus the notes of yours that match a problem" | web/main.tsx:35 | Page run: the list went from 6 to 7 with the filter note from Try it, stayed at 7 after "hello there" (no match), and went to 8 with the filter note again, spaces around it.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.
- A real model: none was available, only the stand-in gateway.

## Pictures

Pending: `main.webp` and `after.webp`. The old `docs/screenshot.png` is no longer linked.

## Unsure

None.
