# Claims and how each was checked

- "None of the four ticked changes fails alone." | web/src/sample/sample.test.ts:16 | vitest, and each row read in the browser
- "Together they fail the loss of zone us-east-1b, and the map shows what is left." | web/src/sample/sample.test.ts:19 | vitest; the same shortfall replayed on a real scheduler
- "It turns to **SHIP** with three changes and $6,589 a month." | web/src/sample/sample.test.ts:25 | vitest and browser; by hand: (4.032 + 2 x 3.072 - 1.15) x 730 = 6,589
- "It has the largest claim, $2,770, and saves $0: the autoscaler answers with twice the pods." | web/src/sample/changes.yaml:4 | vitest and browser; by hand: 72 cores / (8 x 60%) = 15 pods, 72 / (4 x 60%) = 30
- "It now saves $2,943." | web/src/sample/sample.test.ts:33 | vitest and browser; by hand: one node at 4.032 x 730 = 2,943
- "Five changes pass and save $11,106." | web/src/sample/sample.test.ts:38 | vitest and browser; by hand: (3 x 4.032 + 2 x 3.072 - 1.15) x 730 = 12,476, less 1,370 that is committed
- "Ship, hold or nothing to ship, with the reason, the claimed saving and the real one" | web/src/App.tsx:127 | browser: the sample, the best set, and no change ticked show the three verdicts
- "Every change checked alone, and its part in the best set" | web/src/App.tsx:46 | browser: 8 of 8 rows; a patch without a target shows its error in the row
- "One change with a claim of $0 adds over $3,000, and two good ones can break each other." | web/src/sample/sample.test.ts:28 | vitest
- "Limit: 10 changes at a time." | web/src/engine/input.ts:78 | read in code
- "On version 1.33, no critical workload in the 23 replays ended with fewer pods than the engine warned of, and each of the 3 reported shortfalls happened." | tests/real_scheduler.py:165 | run on Kubernetes 1.33.0 with etcd 3.5.21: 23 of 23 as predicted, 3 of them short as warned
- "**Pricing:** one busy hour, for 730 hours a month." | web/src/engine/cost.ts:1 | by hand: today is (28 + 54.72 - 28 / 0.73 + 2 x 1.15) x 730 = 34,065
- "**Limits:** 40 nodes and 800 pods." | web/src/engine/model.ts:13 | 40 nodes, 731 pods and 10 changes searched in 12 seconds, with a Stop button
