# Claims in the README and what backs them

- "Six callers that work today would be refused." | tests/test_replay.py:30 | `pytest -q`, and counted by hand from src/perimeter/sample.py: backup, reporting, patching, training, restore test, export
- "The nightly backup is first, and nobody is paged when it stops." | src/perimeter/replay.py:318 | read on the page and in the answer of `/api/replay`
- "One theft path turns to **Open**." | tests/test_replay.py:77 | pressed in Chromium at 1360 and 390 px
- "**What was repaired** lists five edits." | tests/test_replay.py:98 | pressed in Chromium, five lines read
- "The five theft paths stay closed and one caller is left." | tests/test_replay.py:98 | pressed in Chromium, five times Closed and svc-data-export left
- "**It evaluates service control policies and no other policy type." | src/perimeter/release.py:163 | searched the source for other policy types: none is read
- "Every level from the root to the account must allow a call, and a deny at any level wins." | tests/test_policy.py:93 | `pytest -q`, with a missing allow on one level and a deny on another
- "Wide exemptions are never applied automatically." | src/perimeter/repairs.py:46 | `pytest -q`: a wide repair is not safe, and only safe ones are applied
- "**"Cannot tell" is an answer, and it blocks the yes." | tests/test_replay.py:158 | `pytest -q`, with a rule on a key CloudTrail does not record
- "A listed workload cannot be signed away." | tests/test_replay.py:121 | signed for the backup, it stays refused
- "**Data:** a fixed set of 1,401 records over 45 days." | src/perimeter/sample.py:122 | counted the downloaded sample log: 1,401; by hand 1,204 from Production, 135 out of reach, 62 from staging and sandbox
