# Claims in the README and what backs them

- "Flint Creek reports 84% and may **Go**." | web/src/story.test.ts:16 | story test; 48 of 57 points by hand
- "Cedar Ridge reports 98%, and only 4 of its 10 tests can run." | web/src/story.test.ts:17 | story test; 130 of 132 points by hand
- "Juniper Flats must **Split the test**, at a cost of $67,600." | web/src/story.test.ts:29 | story test; 22,000 + 12 x 1,300 + 30,000 by hand
- "That voids 64 checks." | web/src/story.test.ts:34 | story test; 25 + 40 points in room 2B, less 1 never checked, by hand
- "The report shows 5 changed points, and 3 of them were not in the change record." | web/src/story.test.ts:42 | story test, and the guided path in a browser
- "The manager can go to Juniper Flats, all four dates hold, and the plan falls from $69,400 to $1,800." | web/src/story.test.ts:48 | story test, and the guided path in a browser
- "The cost goes back to $69,400." | web/src/story.test.ts:31 | Send to for Manager set to Cedar Ridge in a browser after the compare
- "It cannot tell whether a reading was really taken." | web/src/evidence.ts:39 | read the rule: it compares two typed values; a made-up pair passes
- "Without a before/after compare, that is every earlier check behind the changed part." | web/src/evidence.ts:53 | evidence test 'a change without a compare voids every check behind it'; also tried a change on a part not in the path and on the same day
- "The app refuses a compare with a changed tag it cannot trace, or with fewer changed lines than the report counts." | web/src/compare.ts:38 | compare tests with an unknown tag, an unmarked line and a report that was cut off
- "One open point in an early test holds up every test after it." | web/src/evidence.test.ts:30 | evidence test: after means named under after, directly or through another test
- "When nobody can finish the work, late days are counted up to 60 working days from today, and the screen says so." | web/src/plan.test.ts:76 | plan test, and a browser run with nobody certified for LIQUID
- "The app prices every allowed group of people at every gate and takes the cheapest total." | web/src/plan.ts:151 | read the loop over all groups; a group that breaks a Send to choice is left out
- "A second, slower program gives the same cost on 300 random weeks of two gates and up to five people." | web/src/bruteforce.test.ts:107 | npx vitest run src/bruteforce.test.ts
- "Who goes where, who is certified for what, and what one more certificate would save" | web/src/plan.test.ts:79 | plan test: 14,000 saved, by hand
- "Limits: 6 gates, 12 tests for each gate, 10 people, 5 lanes and 4,000 points." | web/src/tables.ts:6 | a plan with 6 gates, 12 tests each, 10 people, 5 lanes and 3,960 points took 1.3 s to compute, once, on the review machine
