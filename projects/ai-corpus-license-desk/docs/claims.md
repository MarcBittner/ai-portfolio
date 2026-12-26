# Claims in the README

- "The model may make the terms stricter for you, not softer." | src/licensedesk/reader.py:234 | tests/test_reader.py: stub answers that soften exclusivity, audit and keeping copies; the first two are dropped, the third waits for a person
- "Exclusivity is the exception: it counts only when asked for." | src/licensedesk/reader.py:14 | tests/test_reader.py test_silence_is_read_against_the_publisher
- "Northlight Models offers $5,400,000, and the desk says -$1,016,003 would be left." | web/src/engine.ts:280 | walked the page in Chromium, and worked out separately from the ledger and the rate card: 5,400,000 - 3,289,003 - 2,760,000 - 20,000 - 347,000
- "Below are the 11 rules the draft breaks." | web/src/engine.ts:197 | walked the page: the list heading shows (11)
- "The fee falls to $1,006,000, but $672,914 is left." | web/src/engine.ts:370 | walked the page, and worked out separately: rate card 916,520 at the buyer's 1.10 price level, rounded up, then 1,006,000 - 49,086 - 15,000 - 249,000 - 20,000
- "On 60 random small deals a test tries each combination and gets the same result, within the $1,000 rounding of the fee." | web/src/engine.test.ts:201 | npm test
- "The server makes at most 12 model calls a minute, then uses the rules." | src/licensedesk/main.py:15 | tests/test_api.py test_too_many_model_calls_fall_back_to_the_rules
