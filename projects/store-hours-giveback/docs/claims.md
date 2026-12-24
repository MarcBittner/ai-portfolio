# What backs the README

- "The answer is 105." | web/src/engine/plan.test.ts:108 | npm test; and Try it step 1 in the running container
- "The table shows what a flat cut would break: 26 RFID counts stop fitting, and the week ends $7,134 worse off." | web/src/engine/plan.test.ts:108 | npm test; and Try it step 1 in the running container
- "The one RFID reader is busy until the doors open, so on Monday the morning floor refill gets 1 of its 3 hours." | web/src/engine/week.ts:69 | By hand: 8,200 units at 3,000 an hour is six half hours on one reader, 07:00 to 10:00. Refill is 260 x 0.8 x 60% x 0.8 min x 1.6 = 160 min, six half hours, by 11:00. Two fit. Same on screen
- "It beats adding 28 hours of labor, and the routine now fits every day." | web/src/engine/fixes.ts:90 | Try it step 3: the reader gains $1,600 a week and fits, 28 more hours gain $10 and still break six days
- "The answer is now all 120 hours, and the reader is charged at $35 a week." | web/src/engine/plan.test.ts:108 | npm test; and Try it step 4 in the running container
- "In the sample, no store fits it without repairs." | web/src/engine/plan.test.ts:108 | npm test
- "Tests compare 700 small random days with an exhaustive search." | web/src/engine/place.test.ts:44 and web/src/engine/place.test.ts:64 | npm test: 400 days without a count, 300 with one
- "Uncovered selling hours are shown but have no price, so a flat cut from the latest shift can look cheaper: in the sample it leaves 54.5 hours uncovered." | web/src/engine/plan.test.ts:108 | npm test
- "Hours a repair adds are taken off the answer." | web/src/engine/plan.test.ts:89 | npm test; tried on Covent Yard, 12 hours added, 23.5 cut, and on all eight stores in the peak week
- "A store that does not fit is not released." | web/src/Decision.tsx:30 | Looked for a Release button on each store that does not fit, on both weeks: none
