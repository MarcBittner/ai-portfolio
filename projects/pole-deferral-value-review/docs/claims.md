# Claims in the README and what was run

- "Its $38,600 moves to **Proven to keep**." | tests/test_api.py:73 | recorded 30.5 on pole 1187 in the browser: Measure first -$38,600, Proven to keep +$38,600
- "145 more orders are stopped." | tests/test_money.py:80 | pressed Mark orders stopped for River: 367 to 512 stopped orders, 617 proven before and after
- "**Load the late export** brings 40 stopped orders back." | tests/test_money.py:89 | pressed it after the rate change: 40 fewer stopped orders, 28 fewer booked
- "Signed quarters keep their numbers and show a "restated by" line with the reason." | tests/test_money.py:109 | changed 7 % to 9 % and compared the three signed quarters before and after
