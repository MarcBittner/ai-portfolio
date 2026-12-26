# Claims in the README

- "The app's own numbers would ship 4 of 5 tests, and one is ready." | web/src/io.test.ts:13 | npm test, and read on the page
- "Restarting the router first gains 15.0 points of "fixed" taps and no first-time fixes." | web/src/sample.ts:43 | by hand: 48 + 3 + 21 = 72 against 48 + 4 + 5 = 57 of 100 homes; 48 against 48 stay fixed
- "The curve shows the calls coming back by day 6." | web/src/sample.ts:25 | late calls fall between day 1.5 and day 6; the curve is flat after day 6
- "A test simulates 12 weekly looks at two equal versions: the usual check calls one of them better in over 12% of runs, this one in under 5%." | web/src/engine.test.ts:75 | npm test, 600 runs
- "When the split is further off than chance allows (less than 1 in 1,000), no gain in first-time fixes is shown." | web/src/engine.ts:38 | opened "Check for an outage first": the table and the provider rows say "not to be trusted yet"
- "If they do so as often as in the test, a stage reaches the line in at most 1 of 100 cases." | web/src/engine.ts:71 | by hand for 10 homes at 10%: 5 homes, chance 0.0016; 4 homes, chance 0.0128
- "Limits: 100,000 sessions and 12 MB per log, five logs of your own, 1 to 14 days of waiting." | web/src/io.ts:6 | read in the code; a sixth log and 0 and 15 days were refused on the page
- "Four conditions, then the number of homes asking again that sends each stage back" | web/src/Release.tsx:12 | counted: switch-off, old version reads, notes, watcher
