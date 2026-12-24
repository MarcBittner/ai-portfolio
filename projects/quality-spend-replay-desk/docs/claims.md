# Where the claims are backed

- "The four product areas, the 180 changes and their defects are invented." | src/replaydesk/sample.py:1 | `POST /api/plan` with `{}`: `changes` is 180, four areas
- "The advised plan saves 3,280 waiting hours, but two areas stay above their limit for major defects." | src/replaydesk/plan.py:48 | `POST /api/plan` with `{}`: 7,892 hours now, 4,612 in the plan; Invoices and payments 3.2 of 3, Supplier network 1.6 of 1
- "The same 30 weeks now meet all limits, because the desk knows which tests would have caught those defects." | tests/test_app.py:47 | `pytest -q tests/test_app.py`
- "It costs 24 weeks and saves 483 hours, since three areas wait longer for a reviewer or for the release day than for the pipeline." | src/replaydesk/replay.py:53 | the button pressed on the page, longest wait read per area
- "Major defects at customers rise from 11 to 14." | src/replaydesk/replay.py:48 | the button pressed on the page
- "The desk compares the 128 sets of investments in each area and combines the areas exactly." | src/replaydesk/plan.py:7 | seven investments give 2^7 sets
- "A test checks the result against trying each combination." | tests/test_replay.py:102 | `pytest -q tests/test_replay.py`
- "You can change each suggestion by hand." | web/src/Data.tsx:44 | cause changed on the page after a reading
- "Which kind of test could have caught each defect, and who or what decided that" | src/replaydesk/desk.py:21 | page opened at 1360 and 390 px
