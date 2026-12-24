# Claims and what was run

- "The launch can break in 11 ways", 561 situations for two faults | tests/test_api.py:21 | pytest, and the page in a browser
- "4 of them need only one fault" | src/drill/play.py | the page in a browser
- "The first path": Budget works with 1,500 points, Offers with 1,750 | tests/test_api.py:23 | pytest, and the page in a browser
- "One change is enough" for it | tests/test_fix.py:42 | pytest
- "Nine more changes come up" | src/drill/fix.py | the page in a browser
- "No change in the result can be left out" | tests/test_fix.py:33 | pytest
- "It still holds" at three faults, and at four | tests/test_fix.py:26 | pytest, and the page in a browser
- "The tests also run an ordinary worker" and it breaks in the same ways | tests/test_play.py:85 and :90 | pytest; two deliberately wrong copies of the search made it fail
- "The case where the call arrives after its own cancel" | tests/test_play.py:43 | pytest
- "A search stops after 6 processor seconds" and changes after 15 | tests/test_api.py:60 | pytest with shorter limits
