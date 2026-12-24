# Claims and where they are backed

- "Marten leads with 79% and the heading starts with **Do not publish**." | tests/test_audit.py:120 | pytest, and the page read in a browser: 19 of 24 runs, counted by hand from tasks.json
- "Press **Publish release**: it is refused, and the four tasks that block it are named." | tests/test_api.py:16 | pytest, and pressed in a browser
- "It is not applied, because a patch known to be wrong would then pass." | tests/test_audit.py:43 | pytest, and pressed in a browser
- "12 stored patches are graded again and 6 verdicts change." | tests/test_audit.py:50 | pytest, and pressed in a browser
- "Heron rises from 67% to 83%." | tests/test_audit.py:120 | pytest: 16 of 24 runs, then 20 of 24
- "Open **Split a row that has quoted cells** and press **Add test_doubled_quotes**: Marten's four passes turn into failures." | tests/test_audit.py:59 | pytest, and pressed in a browser
- "Open **Compare version numbers** and press **Seal the repository history**: its 12 runs become void." | tests/test_audit.py:79 | pytest, and pressed in a browser
- "Heron is now first with 95% and Marten has 70%." | tests/test_audit.py:120 | pytest: 19 of 20 runs and 14 of 20, counted by hand
- "The release must still call it a tie: Heron does better on only 2 of the 5 scored tasks." | tests/test_api.py:25 | pytest; by hand the gaps are +1, +0.5, -0.25, 0, 0, so 4 of 8 sign patterns reach the lead and p = 0.5
- "Each task has two correct patches and at least two wrong ones, one of them the original code." | tests/test_audit.py:134 | pytest
- "The tests must accept the correct ones, reject the wrong ones and say the same in five repeats." | src/releaseaudit/audit.py:107 | pytest, one finding of each kind; every repair on every task pressed in a browser
- "After a change to the issue or the repository they are not, because the agents worked with the old one." | tests/test_audit.py:65 | pytest
- "The limit: with fewer than 6 tasks this test cannot prove a lead, however large the gap is." | src/releaseaudit/stats.py:16 | 20000 random sets of 1 to 5 tasks gave no p below 0.05; the largest gap on 5 tasks gives 0.0625
- "If the quoted words are not in the line it names, the answer is dropped and a plain text rule is used." | src/releaseaudit/reader.py:54 | pytest with invented quotes, a wrong line and no verdict
- "The limit: a real quote can still be misread, so the opinion does not touch a score." | src/releaseaudit/api.py:82 | read the handler: it changes no state; the board was the same before and after a read
- "**Grading:** a patch gets a new Python process and 5 seconds." | src/releaseaudit/runner.py:16 | pytest with a patch that does not end
