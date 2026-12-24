# Claims in the README and what was run

- "The plan opens on time in 100% of cases." | web/src/engine.ts:139 | explain.test.ts, "tests three questions, and leaves two for lack of people"; page.test.ts
- "Building every idea as drawn does so in 33%." | web/src/sample.ts:30 | by hand: only Petal drive (55%) and Hand tracking (60%) are too tight for a late fallback, and 0.55 x 0.60 = 0.33; explain.test.ts
- "Hand tracking closes first, on 25 January, and the page counts back from the opening to show it." | web/src/engine.ts:94 | by hand from 8 April: 5 working days, 7 working days, 3 working days and 12 days of lead, 7 working days and 30 days of lead
- "Only 103 of 120 runs were fast enough." | web/src/sample.ts:93 | explain.test.ts, "fails the sample hand tracking log and still opens on time"; walked at 1360 and 390 px
- "Two more ideas move to Test first, and the expected spend falls even with the day rate paid." | web/src/engine.ts:207 | walked in the container, from the sample: Visitor sensing and Fog screen, $301,600 to $297,900 at the sample's numbers
- "All four calls are priced against the whole project." | web/src/engine.ts:271 | engine.test.ts, "matches the four sums worked out by hand"; a call that cannot be done is shown as not possible
- "Every combination is compared, because a day spent testing one idea is not there for another." | web/src/engine.ts:271 | engine.test.ts, "never misses a cheaper plan on 40 random projects", against a plain search
- "To believe that 95 in 100 runs work, it wants 45 clean ones." | web/src/results.ts:65 | by hand: 0.95^44 = 0.1047 and 0.95^45 = 0.0994; results.test.ts
- "A run with no reading counts as a miss, and no log under 10 runs can fail an idea." | web/src/results.ts:7 | results.test.ts, "never drops an idea on a handful of runs": 9 misses of 9 stay open, 10 of 10 fail
- "The limit: each verdict allows a 10% chance of being wrong, and looking often adds to that." | web/src/results.ts:5 | a limit of the method; repeated looks are not corrected for
- "The limit: a test that cannot finish in time is dropped." | web/src/engine.ts:271 | engine.test.ts, "keeps a lock and shows what it costs, and drops one that cannot be done"
- "The server has no route that takes data, so visitors cannot see or change each other's plan." | tests/test_main.py:43 | a POST answers 405; two browser sessions side by side, a budget changed in one stayed as it was in the other
- "The solver is also compared with a plain search of every order on 40 random projects." | web/src/engine.test.ts:143 | npm test
- "Limits: up to 40 parts, 8 open questions and 8 people." | web/src/sheet.ts:5 | readSheets refuses more; engine.test.ts runs the largest size
