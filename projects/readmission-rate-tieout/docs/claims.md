# Claims in the README and what backs them

Each line quotes the README, names the code or test, and says what was run.

- "A hospital dashboard says 14.2% of patients came back within 30 days." | src/readmit_tieout/engine.py:362 | POST /api/reconcile with the sample SQL: 70 of 493
- "The hospital's own records in Epic Clarity say 12.7%." | src/readmit_tieout/control.sql:1 | counted again with plain Python loops over the sample rows, without engine.py: 52 of 408; Cardiology 11 of 65 is 16.9%
- "**Tableau dashboard** reads 14.2%, **Epic Clarity** 12.7%, and the banner says **Do not publish**." | src/readmit_tieout/engine.py:52 | run in the container, read in the browser at 1360 and 390 px
- "Both rates now read 12.7%, 52 of 408." | tests/test_api.py:23 | pytest tests/test_api.py; run in the container, read in the browser at 1360 and 390 px
- "The banner still says **Do not publish**: 23 stays are wrong and cancel out." | src/readmit_tieout/engine.py:325 | run in the container, read in the browser at 1360 and 390 px; 7 + 4 + 5 + 2 + 3 + 2 = 23
- "Cardiology looks within its 15% goal and is really over it." | tests/test_api.py:26 | pytest tests/test_api.py: 13.1% on the dashboard, 16.9% in Clarity
- "Seven stays are left." | tests/test_api.py:32 | pytest tests/test_api.py; run in the container, read in the browser at 1360 and 390 px: 2 + 3 + 2
- "Two stays remain, because a removed row has no update date to follow." | tests/test_api.py:34 | pytest tests/test_api.py; run in the container, read in the browser at 1360 and 390 px
- "There are 16 known causes." | src/readmit_tieout/causes.py:6 | counted the entries of CAUSES without `unexplained`
- "**Data:** about 1,800 encounters from a fixed seed, shaped like a small part of Clarity." | src/readmit_tieout/sample.py:164 | counted the generated rows: 1,820 in Clarity and 1,820 in the warehouse
- "**The corrections add up to the gap.** Each wrong row has one cause and one correction." | tests/test_rules.py:45 | pytest: the last running total equals Clarity, for the hand case and four months
- "Each query runs in its own process with a memory limit, one at a time, so a runaway query is stopped and the app goes on." | tests/test_rules.py:256 | pytest; in a 256 MB container: a 2 GB answer, a 400 MB value, an endless recursion and eight heavy queries at once; the next request was answered
- "This app compares the two stay by stay, says why each wrong stay is wrong and where to fix it, and makes no release files until every stay matches." | tests/test_rules.py:49 | pytest: equal totals with 6 wrong stays are refused
