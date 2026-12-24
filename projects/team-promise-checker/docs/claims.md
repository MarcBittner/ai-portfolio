# Claims and what was run

- "The headline says that 2 of 3 promises will probably break." | web/src/view.test.ts:24 | Vitest, and the page in a browser at 1360 and 390 px
- "The chance for the MCP project goes from 1% to 75%, because its licence check waits for the licence rules." | web/src/view.test.ts:27 | Vitest, and the button pressed in a browser
- "All 3 promises are now likely to hold." | web/src/view.test.ts:13 | Vitest, and the button pressed in a browser
- "The MCP date breaks again, at 5%, and the list has new changes." | web/src/view.test.ts:30 | Vitest, and the number typed in a browser
- "Limit: with 500 runs, a chance near 50% can still be off by about 4.5 points." | web/src/engine.ts:4 | worked out: two standard errors are 2 x sqrt(0.25 / 500) = 4.5 points
- "A team at the limit took 11 seconds on a small machine." | web/src/data.ts:38 | one timed call with 25 people, 60 tasks and 62 changes to try: 10978 ms
