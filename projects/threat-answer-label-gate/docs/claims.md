# What backs the README

- "The ATT&CK 17 extract holds 665 Enterprise techniques." | src/answergate/attack.py:9 | `len(TECHNIQUES)` printed 665 and the version field reads 17.0
- "It limits the accuracy score to 4 until a person rules on it." | src/answergate/gate.py:14 | scored a pair above the cap, then with a ruling: `pytest tests/test_gate.py`
- "stays dotted, not marked as an error." | tests/test_claims.py:102 | `pytest tests/test_claims.py`; the sentence was marked critical before the fix, now it gets no verdict
- "If both answers have a critical finding, the only label accepted is Neither: send for a rewrite." | src/answergate/gate.py:68 | tried A, B and same on the third pair, all refused: `pytest tests/test_gate.py`
- "If the source behind it changes, the ruling stops counting." | src/answergate/judge.py:524 | `pytest tests/test_gate.py`, a ruling made against revision 1 is dropped under revision 2
- "The limit: it knows five kinds of claim and can miss one." | src/answergate/model.py:14 | counted the keys of `KINDS`
- "It says 1 row in the file, 1 held back." | web/src/Ledger.tsx:51 | walked the five steps in Chromium at 1360 and 390 px, then read the downloaded file
- "Both rows are in the file, and the older prompt now starts with Answer as of 14 May 2026." | src/answergate/gate.py:252 | same walk, second download after Pin the date
- "step matching knows six kinds of response step." | src/answergate/steps.py:17 | counted the keys of `STEPS`
