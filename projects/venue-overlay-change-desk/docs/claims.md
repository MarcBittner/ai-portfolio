# What was run for the sentences in the README

- "All eight requests are in, and the plan fails six of its eight checks." | web/src/core/sample.ts:29 | issue.test.ts names the six; seen in the browser at 1360 and 390 px
- "The plan zooms to the spot: 18 ft left where 20 are needed, between the broadcast compound and a new generator." | web/src/core/rules.ts:51 | by hand: lane from 40 to 66 ft, compound down to 44, generator from 62, so 62 - 44 = 18; pressed in the browser
- "Four requests go in, and all eight checks pass." | web/src/core/search.ts:14 | issue.test.ts names the four; pressed in the browser
- "The answer is to lower it from 8 to 6.5 ft." | web/src/core/counter.ts:35 | issue.test.ts; pressed in the browser
- "The offer also says what is still lost: 8 wheelchair spaces without a full view." | web/src/core/evaluate.ts:282 | issue.test.ts; read on the offer in the browser
- "Five requests are in and everything passes." | web/src/core/evaluate.ts:289 | pressed in the browser, the headline reads 5 of 8 requests in, all eight checks pass
- "Press **Issue decision**, which stays off while a check fails." | web/src/App.tsx:107 | button is disabled with all eight in; issue() also throws, issue.test.ts
- "The app tries each combination, 256 for eight requests, and takes ten requests at most." | web/src/core/search.ts:26 | 2 to the power 8 is 256; an eleventh request is refused, decide.test.ts and by hand in the browser
- "One Must outranks any number of Shoulds." | web/src/core/search.ts:13 | decide.test.ts, one Must against two Shoulds; the comparison looks at Musts first
- "A lower camera changes no seat view, so Ticketing has nothing to sign and the federation review starts two days sooner." | web/src/core/evaluate.ts:126 | issue.test.ts: the start moves from day 8 to day 6
- "The search moves a request up to 60 ft at full size, nearest place first, then makes it smaller in steps of 10%, down to half." | web/src/core/counter.ts:9 | decide.test.ts for a move, a smaller size and no answer; four counter-offers pressed in the browser
- "At most ten open requests and 120 plan items." | web/src/core/parse.ts:5 | constants MAX_OPEN and MAX_ITEMS
- "A very large venue takes a few seconds to weigh." | web/src/core/search.ts:23 | 116 plan items, 10 requests, 1,024 packages: 5.5 seconds in Node 22 on the review machine
- "The server accepts no data, so visitors do not see each other's work." | src/overlaydesk/main.py:38 | test_main.py posts and gets 405; two browser contexts, a change in one did not show in the other
- "One invented arena, 21 plan items and eight requests." | web/src/core/sample.ts:5 | counted
