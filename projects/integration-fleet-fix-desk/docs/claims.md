# Claims and what was run

- "Where dates read the same in both formats, the proof says it cannot tell and names those clients." | src/fleetfix/desk.py:457 | proof of DD/MM/YYYY at Harborline Dental: names 5 clients, tests/test_desk.py
- "It is blocked when a client that loaded would stop or drift from its rows on file, when it loosens a safety check, or when over 20% of the known rows it loads would get another value in one field." | src/fleetfix/desk.py:421 | a right date format sent together with a wrong end date, plan, tier or mode, each blocked, tests/test_desk.py:165
- "Up to 20% moved start dates pass this check, which is how 3 files loaded wrong." | src/fleetfix/world.py:21 | pytest, tests/test_desk.py:63
- "The edit is blocked: 7 clients still send the old format, and 4 old overrides hide the fix." | tests/test_desk.py:45 | guided path in a browser: 6 would stop, 1 would load other values, 4 hidden
- "It also finds 3 clients whose wrong dates had loaded without an error." | src/fleetfix/desk.py:341 | guided path in a browser
- "The first screen shows that 106 files were loaded and how many rows changed." | tests/test_desk.py:99 | pytest and guided path: 103 recovered and 3 corrected
- "Each file is recognised and 0 rows change." | src/fleetfix/ledger.py:54 | Load the same files again, also after a container restart: 106 of 106, 0 rows
- "The nightly run is one process: reading and checking the 2,518 files took 0.4 seconds in the container with half a CPU, measured on 24 December 2026." | src/fleetfix/desk.py:80 | timed inside the container with 256 MB and 0.5 CPU
- "Data: a fixed seed makes 2,400 integrations from 16 sources, with 8 to 14 people per client." | src/fleetfix/world.py:146 | tests/test_desk.py:30
- "Up to 64 recent results stay in its memory." | src/fleetfix/desk.py:651 | read in the code

Counted again from the file text without the app's reading code: 103 of 118 integrations stopped at Harborline Dental, 1,139 people in their files.
