# What backs the README

Each line: the sentence, where the code does it, what was run.

- "The dashboard says 99.0%, readers really used 50.2%, the contract asks for 75.0%." | web/src/core/analyse.ts:158 | test at web/src/view.test.ts:97; recounted in Python from the example log: 826 of 834, 484 of 964
- "219 X-rays called "XR Chest mobile" were never sent, a name first seen on 12 October 2026." | web/src/core/analyse.ts:101 | test at web/src/view.test.ts:97; the 219 recounted in Python from the example log
- "Training alone would add 1.7 points." | web/src/view.ts:49 | the test "the first sentences name the cause" in web/src/view.test.ts
- "The first date that would pass is 24 January 2027." | web/src/core/plan.ts:226 | test at web/src/view.test.ts:97; typed into the page in a browser
- "Use is now 71.2%." | web/src/core/plan.ts:269 | test at web/src/view.test.ts:97; read on the page after the two buttons
- ""Studies flagged urgent are reported sooner" looks true in the raw figure, 72.7%." | web/src/core/claims.ts:80 | test at web/src/view.test.ts:97
- "Within the same referral source only 0.5% is left, so the app says **Do not say it**." | web/src/core/claims.ts:63 | test at web/src/view.test.ts:97; read on the page
- "Flagged and unflagged studies are compared within one referral source, at least 20 on each side, and against 200 random shuffles of the flags." | web/src/core/claims.ts:68 | tests in web/src/core/claims.test.ts, with 19 on one side and with noise
- "An unknown number or date, a figure given as the wrong thing, a missing request date or a clinical claim drops the draft." | web/src/core/note.ts:43 | tests in web/src/core/note.test.ts; stand-in models that added a figure, swapped two figures and sent HTML were all refused
- "A slow model is dropped only after 40 seconds." | src/usage_review/note.py:23 | a stand-in model that sent one byte a second was dropped after 40.4 seconds
- "A model draft sends the figures and requests in the note to the server, which does not store them." | src/usage_review/main.py:43 | read the handler: it only passes the facts on; a 30,000 byte body is refused in tests/test_app.py
- "Below 100 eligible studies it gives no plan." | web/src/core/plan.ts:212 | test with 99 studies in web/src/core/plan.test.ts
