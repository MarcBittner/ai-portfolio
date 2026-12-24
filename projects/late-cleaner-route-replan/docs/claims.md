# Claims

What the README says, where the code or test is, and what was run.

- "Leaving on time delivers 8 of 12 orders in full, holding the vans 10, and coming back for the bags 12." | tests/test_night.py:49 | pytest; the same numbers read from the page in Chromium
- "**Northside Cleaners** is 2 h 10 min late." | web/src/store.ts:81 | npm test: 16:30 to 18:40
- "It now covers 11 orders." | tests/test_night.py:84 | pytest, and the guided path in Chromium
- "Now two customers get only their ready bags." | tests/test_night.py:71 | pytest, and the guided path in Chromium
- "Each stop against the window promised to the customer" | tests/test_night.py:55 | pytest: each stop of the three sample options lies in its window
- "**The advice puts on-time customers before late orders.**" | tests/test_night.py:272 | pytest: holding delivers 2 late orders and loses one on-time customer, and is not advised
- "One kept window counts more than 23 rescued orders, the most one night can hold beside it." | src/nightdesk/routing.py:10 | 10,000 against 23 times 100; 24 orders a night is enforced in parse()
- "If something differs, nothing is written." | tests/test_night.py:77 | pytest: 409, no steps stored; also with both changes at the same moment
- "**A route is checked again when it is sent, until the first van loads.**" | tests/test_night.py:167 | pytest: after the first load, sending is refused
- "A delivery scanned without signal stands, also when dispatch has replaced the route meanwhile: the scan names the order, not only its place on the route." | tests/test_night.py:295 | pytest: two scans of the old route after a new one was sent
- "Each scan has an id, so a batch that arrives twice counts once." | tests/test_night.py:138 | pytest, and "Send the last scans a second time" in Chromium
- "each van's stops are tried in the orders that keep the windows, with one return to the hub at any point." | src/nightdesk/routing.py:90 | pytest: compared with trying everything
- "The sample night is searched completely." | src/nightdesk/routing.py:126 | the answer for the sample night says complete for all three options
- "A test compares 60 small nights with trying everything." | tests/test_routing.py:112 | pytest: 60 random nights of 5 orders and one van
- "Larger nights keep the 1,500 best routes at each length, and the page says so." | src/nightdesk/routing.py:11 | 24 late orders in Chromium: the page says there are too many routes to try them all
- "each visitor has a night of their own, without a sign-in." | tests/test_night.py:175 | pytest, and two browsers at once
- "Nights unchanged for 3 hours, or beyond the newest 400, are deleted when a new one starts." | src/nightdesk/nights.py:18 | read in create(); not run for 3 hours
- "Scans waiting on a van's phone survive a reload." | web/src/store.test.ts:75 | npm test, and a reload plus a container restart in Chromium
- "With more than 8 late orders, each stays on its own van." | src/nightdesk/routing.py:13 | 24 late orders on 3 vans: each van kept its own 8
