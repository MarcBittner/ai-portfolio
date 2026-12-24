# Where each claim in the README is checked

`npm test` runs in `web/`. Line numbers point at the rule or at its test.

- "28 blades are free, 32 are on hold, 23 have shipped and are suspect." | web/src/core/walk.test.ts:19 | npm test; also counted by hand from the sample: F1 has 28 blades in house, F2 has 32 in house and 24 shipped, one of which is the defect
- "2 of 4 orders can leave." | web/src/core/walk.test.ts:21 | npm test; read on the first screen in a browser
- "Press **Record results**, which shows 14 pass, 0 fail." | web/src/core/walk.test.ts:24 | npm test; the button read in a browser. By hand: 9 clean blades close the drift on each side, 4 of them in run 204 count for both, so 4 + 5 + 5
- "All 4 orders can leave, and the customer notices shrink to 15 blades." | web/src/core/walk.test.ts:28 | npm test; pressed in a browser at 1360 and 390 px
- "Its last 32 accepts are void, two causes open again, and blades you just released are on a customer notice." | web/src/core/walk.test.ts:32 | npm test; pressed in a browser. By hand: 4 days of 8 blades since the check on 10 December
- "1 of 3 open orders can leave." | web/src/core/walk.test.ts:34 | pressed in a browser: 1 can leave now, 2 after one more inspection
- "The plan grows to 5 blades." | web/src/core/walk.test.ts:36 | npm test; pressed in a browser
- "Press **Record results**, and all three can leave again." | web/src/core/walk.test.ts:39 | npm test releases all of them; pressed in a browser
- "The defect, the next step, the three piles, and what a hold on the alloy heat alone would miss." | web/src/core/walk.test.ts:20 | npm test: 40 suspect blades missed, 4 free blades stopped
- "A station can clear a suspect blade only after showing 90% detection at 95% confidence." | web/src/core/engine.ts:177 | npm test, 'counts an escape as a miss': the blade goes back on hold once the station is below 90%
- "29 of 29 known defects is enough." | web/src/core/engine.test.ts:38 | npm test against the closed form: 0.05^(1/29) = 0.9019; 28 of 28 gives 0.8985
- "The escape itself counts as a miss, and 29 of 30 is not." | web/src/core/engine.test.ts:106 | npm test; the one-miss equation solved separately in Python gives 0.8514
- "Limit: the desk trusts the study you enter, and a blade outside all open causes needs only a valid accept." | web/src/core/engine.ts:335 | read; in the sample, runs 206 and 207 are freed on accepts from XR-1 once the drift is closed
- "Every accept since the station's last passed check is void." | web/src/core/engine.test.ts:91 | npm test; an accept before the last passed check still stands
- "A later pass does not bring them back." | web/src/core/plan.test.ts:101 | npm test: 0 blades free after the later pass
- "If a bad batch shows the defect in 1 blade in 4, enough clean blades make "this batch is bad" too unlikely." | web/src/core/engine.test.ts:56 | npm test: nine clean blades leave 10.03%, ten leave 7.8%
- "In the sample, one at a time costs $22,000 more." | web/src/core/walk.test.ts:25 | npm test: only SO-504 stays, which costs 22000 if late
- "Limit: it assumes the blades pass, and compares at most six ways to close a cause." | web/src/core/plan.ts:9 | read; 1,600 random cases gave the same plan as a slower search that adds one blade at a time
- "A mistake is named by table and line, and nothing is loaded until all are fixed." | web/src/core/csv.test.ts:20 | npm test; tried with empty tables in a browser
- "your tables are never sent to the server." | src/castdesk/main.py:8 | read: the page makes no request after loading and the server has no route that takes data; pytest gets 405 for a POST
