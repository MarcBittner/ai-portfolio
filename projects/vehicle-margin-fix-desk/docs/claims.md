# Claims in the README

- "The model joins mass, water, power, heat and thrust, and tries all 128 combinations of the seven fixes." | web/src/engine/plan.ts:42 | npm test; the page printed "128 combinations checked"
- "The limit: that number is one guess for all fixes, which you change under **Your data and rules**, and added mass and water are taken as given." | web/src/engine/rules.ts:4 | changed the field from 25 to 60 in a browser
- "One day with the flow meter has a 30% chance of sparing the new nozzle, and a 20% chance of showing that this set is not enough." | web/src/sample.test.ts:36 | npm test and the walk in a browser
- "Two fixes are enough, ready on day 21 of 26." | web/src/sample.test.ts:27 | npm test and the walk in a browser
- "For a set that closes, the page also gives the least chance that the four hold together: 100% less the four misses." | web/src/words.ts:35 | npm test, with 90%, 95%, 100% and 100% giving 85%
