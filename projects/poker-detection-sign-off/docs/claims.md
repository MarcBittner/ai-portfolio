# Claims in the README

- "This rule looks right in 43 of 47 cases on the first verdict." | tests/test_api.py:24 | POST /api/assess with the sample: 36 right, 11 wrong, 7 overturned, so 43 of 47 before appeals
- "After appeals it is 36 of 47, with 11 innocent players listed below." | tests/test_api.py:24 | same request, and the list on the page
- "The new thresholds come from weeks 1 to 4 and are judged on weeks 5 to 8." | src/signoff/records.py:137 | POST /api/assess: learning 1 to 4, judging 5 to 8
- "The rule now hits 32 cheats and none of the innocent players in the checked cases." | tests/test_api.py:34 | POST /api/tighten, then /api/assess: 32 right, 0 wrong
- "It is refused: the live rules and this one need 104 case hours, and the team has 100." | tests/test_api.py:41 | POST /api/sign-off answered 409 with 104 and 100
- "The share shown is the low end of a 95% Wilson interval, so 8 right out of 8 proves only 74.7%." | src/signoff/records.py:47 | 8 / 10.706 by hand is 74.7%
