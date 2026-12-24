# What backs the README

Each line: the sentence, where the code does it, and what was run.

- "The records show 48% done by size and a 32 in 100 chance of making the date." | src/review.ts:28 | By hand: the 30 closed tickets hold 58 points, the 7 open items 63, and 58 / 121 = 48%. For the date: 63 points must fit in the 8 weeks before March 8. The mean pace is 7.25 and the standard deviation 3.38, so 8 weeks give 58 with a deviation of 9.56, and the chance of 63 or more is about 32%. `npm test` runs the simulation in tests/guided-path.test.ts.
- "The plan is now On track, at 89 in 100." | tests/guided-path.test.ts:21 | `npm test`, and the button pressed in Chromium at 1360 and 390 px.
- "The same plan drops to 16 in 100 and is Likely to miss." | tests/guided-path.test.ts:21 | `npm test`, and the button pressed in Chromium at 1360 and 390 px.
- "The plan is at 88 in 100." | tests/guided-path.test.ts:21 | `npm test`, and the button pressed in Chromium at 1360 and 390 px.
- "Sets each team's reported status beside a status worked out from its records, with four delivery measures" | src/review.ts:11 | By hand for the first team: 58 of 83 committed points is 70%, and 4 of 10 releases failed. `npm test` runs tests/guided-path.test.ts.
- "The work left is simulated 4,000 times at the pace of the last 8 weeks." | src/forecast.ts:4 | Read in the code. The eight weekly totals were added up by hand from the ticket list.
- ""On track" needs 85 runs in 100." | src/forecast.ts:79 | `npm test`. The chance shown is rounded down, so 85 is not shown for a plan that falls short.
- "Accessibility and student privacy work is not up for cutting." | src/plan.ts:12 | Tried by button, by a request to the API and by a hand-written page address. Each was refused.
- "A draft that drops a cut, or adds a date or a number, is replaced by the rule-based note." | src/note.ts:77 | `npm test` runs tests/note.test.ts with seven false additions, such as "March 22", "two million" and a wrong year. Three of them got past the first version.
- "The server keeps no plan, so visitors do not see each other's cuts, and reload, back and a server restart keep the plan." | src/server.ts:15 | `npm test` runs two visitors with different plans. Reload, back and a container restart were tried in Chromium.
- "Without the address, or after 10 seconds with no answer, the note is written by rules." | src/note.ts:111 | Run with no address, with a dead address, and with a server that accepts and stays silent.
