# What backs the numbers and strong words in the README

- "The storage firmware ends at 05:30, its backout would run to 07:00, and the window closes at 06:00." | tests/test_reading_and_grade.py:17 | By hand: 03:30 + 120 min = 05:30, + 90 min = 07:00. pytest, and read on the page
- "A new answer opens with the verdict **Accept** and lists the 4 steps that had to change." | tests/test_api.py:56 | By hand: CHG-1 needs another owner, CHG-4 waits for the backup, CHG-5 waits for CHG-4, CHG-7 goes. pytest and a browser walk
- "Ten rules can catch a planner who forgets them, one only sometimes." | tests/test_rules_and_solver.py:77 | pytest: nine catch it, the shift rule sometimes, the deadline rule not
- "The deadline rule **Tests nothing**: a plan that ignores it still comes out right." | tests/test_rules_and_solver.py:77 | By hand: core switch first, so the patch ends 23:15, before 02:00. pytest
- "Press the **Set** button there (`CHG-1 due` to `Sat 23:00`), then **See the answers**." | tests/test_rules_and_solver.py:85 | pytest and a browser walk
- "**Answer B** has gone from Accept to Reject." | tests/test_api.py:72 | pytest and a browser walk
- "The page names three rules that clash and offers three repairs." | tests/test_rules_and_solver.py:111 | By hand: backup 23:00 + 90 min = 00:30, after the 00:00 expiry. pytest and a browser walk
- "Code refuses a quote that is not in the answer, and reads the time and owner from the quote itself." | tests/test_api.py:192 | pytest with a forged quote and with a model that changes the time
- "The solver tries the possible orders and owners and keeps the plan with the fewest changed steps." | tests/test_rules_and_solver.py:139 | pytest: 12 random briefs against trying every hour and owner
- "Each request gets 6 seconds of search." | src/answercheck/main.py:23 | A brief with 8 interchangeable changes and 6 people came back in 6.2 seconds, marked as cut short
- "The solver is compared with trying every hour on 30 random small briefs, corrections on 12." | tests/test_rules_and_solver.py:156 | pytest
- "up to 8 changes, 6 people, 4 change windows and 12,000 characters per answer." | src/answercheck/model.py:65 | Read in the code. pytest sends an answer that is too long
- "the server stores nothing." | src/answercheck/main.py:31 | No file or database write in src. A second visitor and a restart were tried in the browser
