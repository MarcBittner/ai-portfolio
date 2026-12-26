# Claims and where they are backed

- "The page turns to "All 18 dates hold this week", and the plan lists who takes over what." | tests/test_rescue.py:51 | pressed the button in the container: 18 of 18
- "Now three dates break." | tests/test_rescue.py:66 | pressed both events in the container: DB, VPN and SW-A
- "Tests compare it with a program that tries each possible plan on 25 small weeks." | tests/test_plan.py:115 | ran the test: 25 of 25 equal
- "The limit: each search stops after two seconds, and the page then says that a better plan may exist." | src/weekdesk/plan.py:12 | planned six invented weeks of 40 jobs and 12 people in the container: three hit the limit and said so
- "Up to 40 jobs, 12 people and 6 windows." | src/weekdesk/model.py:50 | sent 41 jobs: refused
- "A vendor day needs two days of notice." | src/weekdesk/rescue.py:100 | the API refuses a vendor on Tuesday
- "The app solves the whole week once for each step and shows the ones that lower the loss." | tests/test_rescue.py:118 | took each helpful step in 60 random weeks, twice in a row: the dates saved were the ones named
