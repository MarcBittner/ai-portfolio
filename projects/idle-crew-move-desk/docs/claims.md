# Where each number and strict sentence in the README comes from

- "Five crews stand still, which costs $37,500 a day." | tests/test_app.py:30 | pytest; 5 crews x 7,500
- "Four moves are worth $118,016 over two weeks." | tests/test_app.py:33 | pytest; 33,863 + 31,653 + 30,000 + 22,500
- "Crew 07 now loads out today and the plan is worth $125,516." | tests/test_app.py:40 | pytest; one idle day less, 118,016 + 7,500
- "Crews 18 and 19 turn out to be on plan." | tests/test_app.py:88 | pytest, and pressed in a browser
- "Eight days of engine hours and ten days of bookings for each crew. Press a crew for the values" | src/movedesk/main.py:163 | read on the page
- "A crew is free when 98 percent of the tons are logged and the engine stands." | src/movedesk/check.py:8 | pytest, test_finished_but_still_booked
- "After 60,000 tries it stops, and the page says so." | src/movedesk/plan.py:13 | 60 free crews and 60 open jobs in the container with half a CPU: stopped after 0.84 s
- "Limits: 60 crews, 4,000 rows a table, 900 KB." | src/movedesk/main.py:20 | pytest, test_too_much_input_is_refused
- "Road miles are straight miles times 1.2, and a haul covers 400 a day." | src/movedesk/plan.py:10 | read the code
