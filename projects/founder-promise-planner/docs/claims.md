# Claims in the README and what backs them

- "The customer dates could be met, but only with shortcuts that cannot be repaid by 2 April: 52.3 build days are needed and 49 are available." | web/src/story.test.ts:19 | npm test. By hand: 65 working days x 4/5 = 52, less 0.1/5 a day of support for 50 + 47 + 35 + 20 customer days = 3.04, leaves 48.96
- "The nightly export moves to 2 February, and all 4 promises hold." | web/src/story.test.ts:25 | npm test, and the same clicks in a browser at 1360 and 390 px. By hand for 2 February: 17.05 days due, 17.38 available
- "The plan breaks again and new answers appear." | web/src/story.test.ts:45 | npm test, and the same clicks in a browser
- "**The answer is worked out, not guessed.** The planner searches the mixes of ways and drops only those that cannot win." | web/src/engine.ts:112 | npm test: the comparison with the slow program
- "A test compares it with a second, slower program that tries each mix and each order of work on 600 small random plans." | web/src/bruteforce.test.ts:77 | npm test. Plans of 2 to 4 pieces and 1 to 3 promises; one-way doors are left out by both programs
- "The planner does not pick a way marked like this by itself." | web/src/engine.test.ts:69 | npm test
- "It is found by trying each later working day up to the end of the window, because hand work can make a later day worse." | web/src/engine.ts:218 | npm test
- "Code refuses a customer, date, amount or need when its quoted words are not in the note." | tests/test_reader.py:117 | pytest, and a test server that answered with a wrong amount, a wrong signature and a need the note refuses
- "**Limits:** 14 pieces, 8 promises and 26 weeks." | web/src/check.ts:4 | npm test; a ninth promise was tried in the browser
- "At most 120 model calls an hour for each server process." | src/promiseplanner/main.py:20 | pytest
- "The sample starts on 4 January 2027." | web/src/sample.ts:9 | Reset sample data pressed in the browser
