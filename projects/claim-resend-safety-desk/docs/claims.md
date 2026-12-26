# Claims in the README

- "**The model never decides on a resend.**" | src/resend/decide.py:96 | read: decide.py imports no model code, and fix.py returns a suggestion only
- "Any other value is dropped, and a fixed rule is tried." | src/resend/fix.py:66 | pytest: seven false or broken answers from a stand-in model
- "14 claims had arrived, 9 never did, and 5 cannot be settled yet." | tests/test_desk.py:37 | pytest, and the walk in a browser
- "A test presses send 20 times at once and finds one new file." | tests/test_desk.py:57 | pytest with 20 threads
- "Press it again: nothing is sent." | tests/test_desk.py:50 | pytest, and the walk in a browser
- "counts only when it was asked at least 4 hours after sending" | src/resend/decide.py:90 | pytest: asked after 1 and after 4 hours
- "**A "duplicate" answer means the payer has the claim.** It then goes to a person, not out as a new claim." | src/resend/decide.py:137 | pytest: the same claim, a changed claim, and a second file that was lost
