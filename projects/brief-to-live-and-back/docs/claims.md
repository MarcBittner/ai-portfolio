# Where each claim comes from

- "Price, stock and dates are read by fixed rules." | src/shared/brief.ts:104 | npm test, test/brief.test.ts
- "Copy with a number, month or weekday that is not in the brief is thrown out." | src/server/copy.ts:30 | npm test, test/http.test.ts: digits, "ten thousand", "April" and "Free" are each refused
- "The model gets the lines meant for the page, the price, the extra and the date." | src/server/copy.ts:21 | npm test, and a stand-in model that printed the request it was sent
- "Words such as "proven" or "best" are refused unless the brief has them." | src/server/copy.ts:5 | npm test, test/http.test.ts
- "Without a model, or when its copy is refused, the page uses the brief's own words and gives the reason." | src/server/copy.ts:64 | npm test, and the container with no address, a dead address and a stand-in model
- "56 orders go through, although some people press twice." | test/readme.test.ts:14 | npm test. By hand: 60 buyers, less the 8th, 23rd, 38th and 53rd, whose card is declined
- "The CRM has 0 records and 56 waiting." | test/readme.test.ts:14 | npm test, test/readme.test.ts
- "55 refunds go out." | test/readme.test.ts:19 | npm test. By hand: 56 orders, less the 12th buyer, whose card is closed
- "5. One person is still owed $38." | test/readme.test.ts:19 | npm test, and the guided path in a browser
- "Card fees are counted as 2.9% and 30 cents." | src/shared/brief.ts:161 | npm test. By hand: 38.00 x 0.029 + 0.30 = 1.402, so 1.40 an order and 78.40 for 56
- "A failed task is asked again after 1, 2, 4 and then 8 seconds, in order, with the same key." | src/server/engine.ts:341 | npm test, test/engine.test.ts, and the CRM down in a browser
- "Data: each browser has its own desk, and the 80 latest are kept." | src/server/engine.ts:54 | npm test, test "visitors have their own desk"
- "A page takes at most 1,000 orders." | src/shared/types.ts:4 | npm test, test "a full page is taken down in one go"
