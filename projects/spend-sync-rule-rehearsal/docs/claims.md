# Claims in the README

- "Read the headline: 17 purchases are wrong in the December ledger." | tests/test_engine.py:169 | the first screen, before anything is pressed
- "The draft rules clear most of it, but Real purchase, not in the ledger shows 2 new." | tests/test_engine.py:174 | the first screen, before anything is pressed
- "Two trips were booked outside the travel tool, so $1,561.50 would vanish." | tests/test_engine.py:174 | $1,284.60 plus $276.90, both seen on the page
- "10 of 20 entries arrive, and the sync does not know which." | tests/test_api.py:39 | the button pressed in the page, once and twice quickly
- "The ledger refuses the 10 it has and takes the other 10." | tests/test_api.py:41 | the batch sent again in the page after a reload
- "December agrees with the source systems at $21,316.35, down from $36,794.95." | tests/test_engine.py:184 | December cards without a booking $18,587.05, plus bookings $3,215.50, minus $486.20, added by hand
- "That includes -$486.20 for a November trip, because November is locked." | tests/test_engine.py:184 | T-701 and C-2009 are one trip of November, posted by both tools
