# Claims

- "The page opens on a ten-line list: 8 matched, 2 waiting for a person." | src/roomlist.ts:71 | live page
- "Three bad rows are quarantined and one order is held." | src/pricejob.ts:24 | live page night-1
- "The model picks from the shortlist." | src/model.ts:27 | npm test
- "A person confirms the pick." | src/app.ts:72 | live page: Use this
- "A match needs one product to fit the listed words." | src/roomlist.ts:52 | node script: ceramic floor tile 12x12 pink matched the gray product
- "An accepted order is not placed twice." | src/orders.ts:23 | live page attempt 3 confirmed; npm test
- "A dearer unsent order waits." | src/orders.ts:136 | live page and npm test
- "Matching itself uses no model." | src/roomlist.ts:40 | read the code
- "Retries: waits of 30, 60 and 120 seconds of simulated time, then dead letter after the fourth attempt." | src/orders.ts:14 | live page
- "Price job: unknown products, prices of zero or less and moves over 40% are quarantined." | src/pricejob.ts:10 | live page showed three quarantined rows
- "Limits: no more than 40 lines are matched, each cut to 200 characters." | src/roomlist.ts:69 | read the code
- "Tests: 7 tests. The eval has 26 lines written alongside the rules, so it does not estimate accuracy on new lists." | src/eval.ts:5 | npm test, npm run eval

## Not run

- The model timeout was not forced. No local run with a model.

## Pictures

pending

## Unsure

- none
