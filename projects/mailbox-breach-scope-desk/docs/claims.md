# Claims checked

- "What the log cannot show" | web/src/scope.test.ts:49 | name of a section, not a claim; the doubts behind it are tested by throttling, a rule filter and a log with a gap
- "431 people are proven." | web/src/scope.test.ts:88 | npm test; by hand: caseload 212 + locked list 140 + 14 single = 366 own, 41 + 18 + 6 = 65 for the plan, 366 + 65 = 431
- "The proven count falls to 220." | web/src/caseFile.test.ts:31 | npm test and in the browser; by hand: 140 + 14 + H1007 = 155, and 155 + 65 = 220
- "Your own patients go from 366 to 590, past 500, so the large HHS report, the media and the Attorney General join the list." | web/src/scope.test.ts:113 | npm test and in the browser; by hand: 366 + roster of 224 = 590.
- "Under **The record**, press **Copy record** or save the list of the 693 people." | web/src/caseFile.test.ts:14 | npm test, and the saved file has 693 rows; by hand: 590 + 65 + 38 = 693
- "`connect-src 'none'` makes the browser refuse requests to other places." | tests/test_main.py:26 | pytest, and a fetch from the page in Chromium was refused
