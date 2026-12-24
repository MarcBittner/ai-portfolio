# Claims in the README and what was run to check them

Each line: the sentence, where the code or test is, what was run.

- "The team can keep 1 of 6 dates, and $348,000 is at risk." | web/src/view.test.ts:29 | worked out by hand in the test: 90,000 + 81,000 + 63,000 + 114,000; vitest, and read on screen in Chromium at 1360 and 390 px
- "Four dates move and the risk rises to $540,000." | web/src/view.test.ts:32 | vitest, and the guided path in Chromium at 1360 and 390 px
- "Booking a partner speech engineer did not pay before the escalation." | web/src/view.test.ts:30 | vitest
- "Press **Take these changes**: the risk falls to $253,500." | web/src/view.test.ts:32 | vitest, and the guided path in Chromium at 1360 and 390 px
- "184 of 200 test calls passed is 92%, but the true rate could be as low as 88.3%." | web/src/engine.test.ts:227 | worked out by hand: (0.92 + 0.006765 - 0.032273) / 1.013530 = 0.8826, one-sided 95%; vitest
- "**Dates come from the planner, not the model.**" | src/promisedesk/letter.py:19 | a stand-in model wrote 1 May 2027 into a letter; the draft was refused and the planner date used
- "**Quotes are looked up in the notes.**" | src/promisedesk/notes.py:119 | a stand-in model quoted words that are not in the notes; the part was left out; pytest
- "**A model's letter is checked before you see it.**" | tests/test_letter.py:37 | pytest, nine bad drafts, each refused with its reason
- "**It works without a model.**" | tests/test_api.py:26 | pytest, and containers with no address, a dead address, a slow model (20 s) and a garbled answer
- "A test compares the order search with trying each order on 60 random boards." | web/src/engine.test.ts:199 | vitest; one extra run on 1,500 boards with leave and part-time people also matched
- "The search stops after 8 seconds, and the screen says so when it did not finish." | web/src/view.ts:15 | vitest for the deadline; a board of 8 customers where each part could follow later stopped in time
- "20 seconds for a model to answer." | src/promisedesk/gateway.py:35 | a stand-in model that slept 60 s: the standard letter came after 20.04 s
