# Claims and where they are backed

- "The plan makes 1,202 of 2,523 answers wrong." | tests/test_api.py:22 | opened the page: 1,202 of 2,523
- "Corrections now replace the claim, and 262 wrong answers remain." | tests/test_api.py:25 | pressed the button: 262
- "No answer is wrong, yet the plan is held: the comparison has met no corrected claim and no pharmacy file sent twice." | tests/test_api.py:27 | pressed the button: 0 wrong, "Not yet", both kinds named in the text
- "It names 70 members whose balance will change, because the old service had it wrong." | tests/test_api.py:29 | the test also checks that in each of them the new service is right and the old one is not
- "The old service stopped getting claims two days before, so 33 answers are wrong." | tests/test_api.py:47 | set the 27th on the page: 33 wrong, claims stop on the 25th
- "Without a key, the same crash takes the plan from 287 wrong answers to 840." | tests/test_api.py:40 | ran both plans against the container: 287 and 840
- "With a key on number and version, a repeated row changes nothing." | tests/test_run.py:68 | ticked the box on the good plan: still 0 wrong
- "Each answer is checked against the newest version of every claim, added up by separate code." | src/cutover/stores.py:155 | tests/test_stores.py compares it with sums done by hand
- "The app plays the changed plan on the same claims and offers the change only if fewer answers are wrong." | src/cutover/judge.py:93 | tests/test_run.py checks four kinds of fix
- "If a kind of message never arrived while both services were compared, the plan waits until it has." | src/cutover/judge.py:77 | tests/test_run.py, the verdict test
- "each request carries the whole plan, and the server keeps no visitor data." | src/cutover/main.py:72 | restarted the container and sent the same plan: same answer
- "the old service must get claims for 5 days after everyone has moved." | src/cutover/judge.py:7 | tests/test_run.py: stop on day 7 is moved to day 11
- "up to 6,000 rows. A faulty row is refused with its line number." | src/cutover/owncsv.py:12 | tests/test_api.py sends faulty rows
