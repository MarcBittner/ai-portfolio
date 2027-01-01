# Claims in the README

- "Proof comes from lots the model has not seen." | src/signoff/judge.py:27 | tests/test_judge.py: a lot with one trained wafer, and wafers run before the last training wafer, both drop out
- "Product and notebook are compared wafer by wafer." | src/signoff/judge.py:68 | tests/test_judge.py: one of 43 wafers changed by hand is found and named
- "A language model may explain, not decide." | src/signoff/note.py:64 | tests/test_api.py: nine model texts; a stand-in gateway answered with a true text, a false number and no answer
- "The notebook claims 91%, yet no site may go live." | src/signoff/release.py:67 | 86 of 94 faulty wafers held out at random = 91%
- "The honest number is 77%, and Northfield changes to **Go live**." | src/signoff/release.py:67 | 105 of 136 faulty wafers in weeks 13 to 20 = 77%
- "It is still wrong on 24.6% of the wafers." | src/signoff/judge.py:70 | 166 of 675 wafers at Lindmoor = 24.6%
- "Weekly cost at 19 levels against today's limits" | src/signoff/judge.py:7 | levels 0.05 to 0.95 in steps of 0.05
- "**Data:** 5,175 wafers from a fixed seed, picked so that each site shows a different problem." | src/signoff/plant.py:63 | 3 sites x 20 weeks x 3 lots x 25 wafers + 9 weeks x 3 x 25 = 5,175
- "Press **Set alarm level** 0.20." | web/src/view.ts:73 | web/src/view.test.ts picks the cheapest fitting level from four points; on the sample it is 0.20: (4 x $900 + 8 x $300) / 7.7 weeks = $778
- "A site goes live if all six checks pass." | src/signoff/judge.py:146 | tests/test_judge.py: six passes go live, and each failing check holds the site or runs it beside
