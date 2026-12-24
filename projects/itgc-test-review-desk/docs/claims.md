# Claims

What the README says, where the code does it, and what was run to check it.

- "The team marked 6 tests effective and 1 holds up." | web/src/desk.test.ts:10 | `npm test`, and read on the first screen
- "20 tested releases passed, but 7 releases in the deployment log are missing from the sampled list." | web/src/desk.test.ts:15 | `npm test`; 130 tickets and 137 deployments counted from the files
- "The 7 releases are now tested, 3 of them fail, and the verdict becomes *Not effective, and the paper says so*." | web/src/desk.test.ts:37 | `npm test`, and the two buttons pressed in a browser
- "The fix now comes too late: about 15 releases would follow, and a retest needs 20." | web/src/runway.ts:33 | by hand: 137 x 31 / 273 = 15.6; date typed in a browser
- "The last day is 22 November." | web/src/runway.ts:31 | by hand: 20 x 273 / 137 = 39.9, so 40 days, 22 November to 31 December
- "Its fix must be live by 19 October, 14 days after the review date." | web/src/runway.test.ts:10 | `npm test`; 5 to 19 October is 14 days
- "AC-01 may still hold with 34 tests in total and no second failure." | web/src/desk.test.ts:22 | `npm test`; the chance was summed separately: 0.109 at 33, 0.098 at 34
- "74 leavers in nine months means 20 more take 74 days." | web/src/runway.test.ts:10 | `npm test`; by hand 20 x 273 / 74 = 73.8
- "A note does not turn a failure into a pass." | web/src/review.ts:150 | `npm test`: reasons tried on a failed item, missing evidence, failing evidence left off the sheet and a wrong conclusion
- "Change the evidence or the sampling policy afterwards and the sign-off lapses." | web/src/desk.ts:29 | `npm test`, and a sample size changed after signing in a browser
