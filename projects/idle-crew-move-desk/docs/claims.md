# Where each number and strict sentence in the README comes from

- "Five crews stand still, which costs $37,500 a day." | tests/test_app.py:30 | pytest; 5 crews x 7,500
- "Four moves are worth $118,016 over two weeks." | tests/test_app.py:34 | pytest; 33,863 + 31,653 + 30,000 + 22,500
- "Crew 07 now loads out today and the plan is worth $125,516." | tests/test_app.py:42 | pytest; one idle day less, 118,016 + 7,500
- "Crews 18 and 19 turn out to be on plan." | tests/test_app.py:90 | pytest, and pressed in a browser
- "Eight days of engine hours and ten days of bookings for each crew" | src/movedesk/main.py:159 | read on the page
- "A crew is free when 98 percent of the tons are logged and the engine stands." | src/movedesk/check.py:8 | pytest, test_finished_but_still_booked
- "Limit: after 60,000 tries it stops, and the page says so." | src/movedesk/plan.py:14 | 60 free crews and 60 open jobs, stopped in under a second
- "Limits: 60 crews, 4,000 rows a table, 900 KB." | src/movedesk/main.py:21 | pytest, test_too_much_input_is_refused
- "Road miles are straight miles times 1.2, and a truck covers 400 a day." | src/movedesk/plan.py:11 | read the code
