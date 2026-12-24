# Where the numbers and strong words in the README come from

- "Read the first line: 2 of 8 sellers can get the email." | tests/test_check.py:44 | opened the sample and read the first line
- "Two people are held back at once, because that mailbox belongs to somebody else." | tests/test_check.py:88 | chose the wrong mailbox in the browser
- "Seven answers still hold, and only one new stage needs a decision." | tests/test_app.py:23 | answered all eight questions and loaded the next export
- "Three totals no longer match the customer's report, and the sellers behind them are held back." | tests/test_check.py:61 | chose Still open and read the totals table
- "The check works out all emails under each likely answer." | src/firstmail/check.py:422 | read the loop and ran the sample
- "A seller waits only for questions that change their own email or total, so two can start before anything is answered." | tests/test_check.py:44 | ran the test
- "For amounts and stage names the check tries the combinations and suggests what makes every total match." | src/firstmail/check.py:345 | ran the test that compares every suggestion with the right answer
- "Nothing is dropped in silence." | tests/test_check.py:93 | read Nina Costa's email with the account missing
- "It sees stage names and nothing else." | tests/test_app.py:72 | captured the prompt in the test
- "If its answer would break the customer's report, the rules answer and the screen says why." | tests/test_app.py:52 | ran the test with a stand-in model that says open
- "At most 3000 rows each and 2 MB together." | src/firstmail/files.py:5 | posted a larger body and got a plain refusal
- "The server keeps nothing, so a restart loses nothing." | src/firstmail/main.py:1 | restarted the container in the middle of the work and went on
