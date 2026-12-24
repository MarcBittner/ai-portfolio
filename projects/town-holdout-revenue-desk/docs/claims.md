# What stands behind the figures in the README

- "First month for $9 brought 193% more new buyers, yet its best estimate is a loss of $207k a year." | web/src/sample.test.ts:45 | `npm test`, and the screen in the container
- "The call becomes Ship part of it, worth $610k a year: only in towns with room, and not to buyers who want to fill one date." | web/src/sample.test.ts:29 | `npm test`, and the button pressed in the container
- "There is no call, because about 183 refunds are missing." | web/src/sample.test.ts:46 | `npm test`, and the screen in the container
- "The call becomes Stop it, a loss of $1.07M a year." | web/src/sample.test.ts:47 | `npm test`, and the late refunds loaded in the container
- "Under House rules, raise its running cost from 4 to 200." | web/src/sample.test.ts:50 | `npm test`, and the field changed in the container
- "Each change town gains one $39 buyer who stays, worth $406k a year across 900 towns." | web/src/csv.test.ts:46 | by hand: 39.00 less 1.131 and 0.30 is 37.569, times 12 months, times 900 towns, is 405,745
- "They know fewer phrases: they read 17 of the 20 unclear sample answers." | src/townhold/reader.py:32 | the 20 sample answers sent to the container without a model: 17 read, 3 left
- "The split by buyer stays shut until at most 15% of the money comes from unread answers." | web/src/engine.ts:224 | `npm test`, the case that opens the split when enough answers are read
- "With both splits in use, the parts share the error, so each needs a 98% range." | web/src/engine.ts:216 | `npm test`: five parts share 10%, so 2% each
- "A test runs 100 changes that do nothing and fails if more than 12 ship." | web/src/luck.test.ts:9 | `npm test`. A longer run of 1,600 changes that do nothing, with other seeds, shipped 107
- "The app sends it no towns, test groups or sales." | web/src/api.ts:4 | the request body read: an id and the wording for each answer
- "A language model only sorts checkout answers into three jobs: fill a date, get steady calls, or tell the town something changed." | src/townhold/reader.py:14 | `pytest`: a fourth job from the model is dropped
- "Yearly figure: test months once, the last one repeated for the rest of the year, less twelve average months from before the test." | web/src/engine.ts:149 | `npm test`: a plain sum over the flyer change's billing rows gives the same figure
- "Ship rule: the whole range is above zero and the best estimate reaches the smallest win worth shipping, $300k in the sample." | web/src/engine.ts:244 | `npm test`, and the smallest win raised to $900k in the container: the results email goes from ship to keep testing
- "A split by buyer shows whose money moved, not what a narrower offer would do, so the note keeps one town in ten out." | web/src/words.ts:105 | the note in the container: 503 towns ship, 56 stay out
