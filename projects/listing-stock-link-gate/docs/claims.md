# What backs the README

- "The answer links nothing until someone presses the button." | web/src/Desk.tsx:94 | asked a stand-in model in the browser: the form changed, the count and the entries did not
- "An unknown item, or units that are not a whole number from 1 to 144, drops the whole answer." | tests/test_propose.py:55 | pytest, 12 bad answers
- "The rule that links without a person uses code only." | web/src/rule.ts:20 | read `decide`: it reads the barcode and the checks and makes no request
- "Linking on the barcode alone gets 101 of 677 links wrong, so the verdict is **Keep this rule switched off**." | web/src/rule.test.ts:73 | npm test, and read on the page
- "Only 3 links are wrong now, but the verdict is **Not proven yet**: the sample is too small to promise 1%." | web/src/rule.test.ts:68 | npm test for the verdict; the 3 was read on the page after both ticks
- "The count drops from 1,840 to 1,169, because 61 sales had each taken 1 instead of 12." | web/src/ledger.test.ts:85 | by hand: 61 x 11 = 671, 1,840 - 671 = 1,169; npm test
- "The stop line is the smallest number of wrong links in 200 that a rule at your limit would reach less than 5% of the time." | web/src/rule.test.ts:41 | npm test; by the binomial sum, 5 or more happens 5.2% of the time and 6 or more 1.6%
- "It catches a bad rule, not a slightly bad one: at 6 of 200, a rule with 5% wrong links is stopped 94% of the time, one with 2% only 21%." | web/src/rule.ts:71 | binomial sum worked out apart from the code: 93.8% and 21.3%
- "The server passes on at most 120 questions an hour, without a key or a model name." | src/linkgate/main.py:16 | pytest, test_calls_are_capped
