# Claims and where they are backed

- "double bookings and short turnovers come out" | src/staydesk/engine.py | tests/test_desk.py, sample and a new booking
- "a fix runs only when you approve it" | src/staydesk/engine.py | tests/test_desk.py, approvals clear the list and a stale one does not run
- "a repeat is ignored, and so is an older version" | src/staydesk/engine.py | tests/test_desk.py, ingest
- "nothing a visitor types is stored" | src/staydesk/api.py | the request carries the whole state; there is no store
