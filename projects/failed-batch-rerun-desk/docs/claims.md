# Where each number and strict sentence in the README comes from

- "1,100 records failed." | web/src/core/run.test.ts:111 | vitest; 40 + 420 + 260 + 220 + 160 records in sample.ts
- "Under Resubmit all, or follow the plan the plain resubmit, pressed 30 times, books 13 payments twice." | web/src/core/run.test.ts:112 | vitest, and read on the page; the 13 payments and their sum were worked out again in Python
- "It has 1,258 calls of other integrations refused." | web/src/core/run.test.ts:112 | vitest, and read on the page
- "30 of the lost calls are found in NetSuite, 22 are not." | web/src/core/run.test.ts:111 | vitest; 52 lost, 30 found
- "5 calls lose their answer and 518 records are not sent." | web/src/core/run.test.ts:123 | vitest, and read on the page
- "The page says All that can be sent is in, and nothing is booked twice." | web/src/core/run.test.ts:117 | vitest checks that each record is there once after a cut and a second run
- "The last sales order is now in at 06:26, a minute after the cut-off." | web/src/core/run.test.ts:137 | vitest, and read on the page
- "Limit: without an earlier refusal, all calls open at that moment are refused." | web/src/core/run.test.ts:60 | vitest; 3 lanes, 3 calls refused, 47 not sent
- "Up to twelve fault groups, with the records behind them" | web/src/core/triage.ts:6 | counted in GROUPS
- "Resubmit all: 20 calls at once in the old order, pressed again a minute after each run until a run adds nothing, at most 40 times." | web/src/core/flow.ts:35 | read in the code; with a limit of 12 the page shows 40 times
- "Limits: 5,000 lines, 20 other integrations, a run of at most six hours." | web/src/core/read.ts:8 | 4,400 records, the sample four times, were planned and resubmitted in under a second
