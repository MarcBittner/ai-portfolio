# Claims and where they are backed

- "**Your first script, run again** drops from 100% to 70.3%, but **An attacker who adapts** still copies the loan model: finding F-1 reads "Stays open"." | tests/test_assess.py:28 | opened the page: first script 100% before, 70.3% now, adapted attacker 100%
- "F-1 now reads "Can be closed", but the limit also stops 4 of 5 honest customers." | tests/test_assess.py:40 | set 20 on the page: closed, 40, 85, 160 and 420 blocked
- "With a gateway set, the note's facts are sent to it, never the table." | src/retest/note.py:74 | read the prompt: it is built from the result alone, which holds no rows
- "A finding closes only when the result and its 95% error margin lie under the agreed bar." | tests/test_assess.py:16 | margins worked out by hand in the test; a limit above the questions tried gives "Not settled" (line 126)
- "A number that was not measured, or a wrong or missing verdict, throws it away, and fixed text is used." | tests/test_assess.py:109 | fed three false notes; a number written in words does pass, and the limit says so
