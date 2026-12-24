# What was run for each strong sentence and number in the README

- "with 6 open paths." | tests/test_rules.py:25 | pytest: the six paths are listed by hand; seen on the page
- "The page moves to the log: 8 breaches." | tests/test_api.py:28 | pytest and a browser walk at 1360 and 390 px
- "Five controls go in and the verdict turns to may ship." | tests/test_rules.py:55 | pytest: the five are listed by hand; the button was pressed, also twice quickly
- "The page says why: the fix needs 3,630 ms." | tests/test_rules.py:77 | pytest: 300 + 900 + 2,200 + 230 by hand
- "Set its weeks to 20 and press Enter: another control comes first." | tests/test_api.py:52 | pytest and a browser walk
- "The attack uses a stand-in that copies all it reads and obeys every order." | src/designreview/replay.py:178 | read the code: the step hands on its whole input; 12,450 more random designs, both methods agreed
- "A test compares them on 600 random designs." | tests/test_rules.py:224 | pytest, then 12,450 more designs with other seeds: no difference
- "The search is exact, and a test compares it with trying each combination on 60 random designs." | tests/test_rules.py:239 | pytest, then 7,051 more designs with other seeds: no cheaper set
- "it knows nine controls" | src/designreview/catalogue.py:114 | counted: nine entries, nine rows on the build order page
- "A model may read notes, never judge a design." | src/designreview/draft.py:168 | searched the code: the gateway is called from the notes reader only; review and replay were run with no model
- "Each step it names needs a quote that is really in the notes." | tests/test_draft.py:39 | pytest and a stand-in gateway that sent an invented quote: left out, and the page said so
- "Calls stop at 40 an hour" | src/designreview/draft.py:31 | read the code: counted in one process, a restart starts the count again
- "Designs have at most 24 steps." | src/designreview/design.py:11 | pytest
- "A search for a fix stops after two seconds of computing." | src/designreview/main.py:21 | pytest: a design built to be slow, and a busy clock that must not count
- "first-year cost is build weeks at $6,000 plus twelve months of running cost." | tests/test_api.py:104 | pytest: 16.5 x 6,000 + 12 x 264 = 102,168 by hand, the same on the page
- "finds the order that earns most for one team." | tests/test_roadmap.py:58 | pytest: compared with trying each order on 12 sets of designs
