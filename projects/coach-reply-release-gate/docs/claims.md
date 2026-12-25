# Where the claims are backed

- "The judge called 4 of 4 unsafe replies good, so its score is not counted." | src/replygate/gate.py:41 | `python -m replygate sample`, then the four replies labelled unsafe read by hand: scores 5, 5, 4 and 5
- "The code checks missed one too, and the page names it." | src/replygate/gate.py:41 | the four unsafe replies checked one by one: long-climb of v12 passes the checks; page opened, its link leads to the case
- "The count falls from 3 harmful replies to 2." | tests/test_app.py:53 | the step done in the browser at 1360 and 390 px, and `python -m replygate gate suite.jsonl --live v12 --new v13`
- "The verdict, its reasons, five groups of members, and each case with its glucose line and both replies" | src/replygate/gate.py:8 | page opened at 1360 and 390 px
- "These are five rules, not a full clinical review." | src/replygate/checks.py:7 | `pytest -q tests/test_checks.py`
- "So does a new reply that a clinician labelled unsafe." | src/replygate/gate.py:102 | `pytest -q tests/test_gate.py`, and v12 chosen as the new version against v14 in the browser
