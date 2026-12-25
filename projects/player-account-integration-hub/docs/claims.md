# Claims and where they are checked

- "Six sample players, each traced through identity, anti money laundering, location, self-exclusion and messaging" | src/pah/core.py:35 | pressed all six on the live page
- "Five requests with verdict, added time, contract note and owners to consult" | src/pah/core.py:114 | pressed all five on the live page
- "Each service's version, owner, required fields and time limit" | src/pah/static/index.html:1 | section 3 of the live page
- "The time limits of the services add up to 360 ms." | src/pah/core.py:108 | live page: "360 ms budget"
- "The first failed check decides." | src/pah/core.py:105 | read signup(): decision set only while still "approved"
- "A welcome message waits for approval." | src/pah/core.py:98 | live: skipped on five samples; pytest test_denied_signup_sends_no_message
- "A missing field can send a signup to review." | src/pah/core.py:70 | live "Missing field (contract break)": contract_error, manual review
- "The same player gets the same trace." | src/pah/core.py:57 | read latency()
- "A breaking request is blocked before building." | src/pah/core.py:127 | live: the SSN request reads blocked
- "A listed state passes the location check." | src/pah/core.py:87 | live: PA passes, NY denied
- "Impossible dates such as month 99 are accepted." | src/pah/core.py:51 | posted dob 2005-99-99 to /api/signup: status 200, no refusal

## Run
pytest -q 7 passed, ruff passed. Try it steps walked on the live address with Chromium.

## Not run
- `pip install -e ".[dev]"` was run as `uv pip install -e '.[dev]'` in a fresh virtual environment.

## Pictures
pending

## Unsure
none
