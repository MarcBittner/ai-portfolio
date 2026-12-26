# Claims in the README

- "Fifteen open routes, with the truck drivers' route to the signing key" | web/src/note.test.ts:10 | npm test: 15 open routes on both lists, counted by hand on the page
- "The answer is yes on day 21, for $87,700 over 26 weeks." | web/src/note.test.ts:16 | by hand: 70,300 for the lasting fixes and 6 weeks of guard at 2,900
- "A guard fills the gap for 6 weeks, until the two-door lock is built." | web/src/note.test.ts:16 | by hand: day 60 less day 21 is 39 days, 6 weeks begun
- "That costs $20,000 more, and the page says why." | web/src/note.test.ts:26 | by hand: 107,700 less 87,700
- "The answer is no, with a route that stays open and the first day that works." | web/src/note.test.ts:33 | npm test: day 14 fails, day 20 works
- "Ending the vendor's service line and locking the wall ports would together stop the remote service, so that pair is refused." | web/src/note.test.ts:78 | npm test: each alone keeps the service, the pair stops it
- "Tests try each combination on the sample and on 400 small made-up sites." | web/src/plan.test.ts:133 | npm test: the sample for day 60 and 45 minutes at line 90, then made-up sites with late fixes and stopgaps
- "one invented plant with 18 ways and 16 fixes." | web/src/sample.ts:1 | counted by hand, and in the last line of the page
- "up to 14 groups, 8 things, 90 ways and 24 fixes." | web/src/site.ts:7 | web/src/heavy.test.ts runs a site of that size
