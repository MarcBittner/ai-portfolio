# Claims

Each line: the README sentence, the code behind it, and what was run to try to break it.

- "Tulsa is number 2 of 20 by on-site tickets, but 252 of its 330 were help desk work." | src/seatplanner/plan.py:217 | counted again from the sample CSV with a separate script; tests/test_api.py:15 in pytest
- "The move is refused, because the help desk would be 0.9 hours a week short." | src/seatplanner/plan.py:127 | 25.87 h added up from the sample CSV by hand, less 25; tests/test_api.py:15
- "The help desk takes on less, and the move to Nashville is back." | src/seatplanner/plan.py:111 | button 2 pressed in a browser at 1360 and 390 px; 20.2 h against 25; tests/test_api.py:15
- "Huntsville costs $108 a year more than Nashville but holds in 5 of 7 cases, Nashville in 2." | web/src/view.ts:30 | button 3 pressed in a browser; tests/test_api.py:50 in pytest
- "Each office's log is replayed to count the fewest visits that meet the deadlines, and one visit clears the open tickets." | src/seatplanner/demand.py:9 | a separate day-by-day simulation gave the same partner bill, $303,359, for eleven offices
- "For each one, SciPy's `milp` solver finds the cheapest mix of driving and partner call-outs that keeps technicians within their hours." | src/seatplanner/plan.py:35 | pytest: test_no_hub_is_booked_past_its_hours_and_every_office_has_an_answer, over all options of the sample
- "If all fail, the page names what to fix." | src/seatplanner/plan.py:245 | pytest: test_when_nothing_passes_it_says_so_and_names_the_least_bad
- "A plan that takes over a minute is stopped." | web/src/api.ts:5 | read only: 40 offices and 20,000 tickets took 3.4 s on half a processor, so the limit was not reached
- "40 offices, 60 seats, 20,000 tickets and 4 MB a request." | src/seatplanner/main.py:14 | 4.1 MB pasted in the browser: a readable refusal; the other limits are in src/seatplanner/model.py and tickets.py
