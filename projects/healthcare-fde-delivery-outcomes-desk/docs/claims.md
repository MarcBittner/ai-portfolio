# Claims

- "Forecasts come from plain arithmetic." | src/fdedesk/domain.py:52 | read team_view; live page: forecasts 14, 16, 9 and 12 matched the formula
- "Each spare engineer, up to two, takes one week off." | src/fdedesk/domain.py:53 | read team_view; ridgeline (1 spare) forecasts 14 from a 15 week path
- "A move is refused if it makes the lending team miss its date." | src/fdedesk/domain.py:112 | ran move() for each pair with 1 and 2 engineers: each refused move left the lender past its go-live week; the live unsafe move was refused
- "The lender must keep at least one engineer." | src/fdedesk/domain.py:112 | POST /api/move alpine to harbor, 3 engineers: refused
- "Ready means four checks pass." | src/fdedesk/domain.py:61 | live page: alpine READY with four PASS; harbor, ridgeline and meridian NOT READY
- "Message pass rate of at least 99%, architecture review held, forecast inside the go-live week, and customer sign-off." | src/fdedesk/domain.py:65 | read signoff and GATES
- "An NPS under 30 or, after rounding, less than 25% of the target reached is a reason." | src/fdedesk/domain.py:80 | read outcome_view; live page: harbor NPS 18 and 11% listed as reasons
- "Two or more reasons mean high risk." | src/fdedesk/domain.py:88 | live page: harbor high with three reasons, the others low
- "The harbor team is forecast for week 16 against a go-live of week 14." | src/fdedesk/data.py:6 | live page, first tab: 16 vs 14
- "It is refused, because meridian would slip to week 15 against a go-live of week 12." | src/fdedesk/domain.py:114 | live page: refused, week 15.0 against 12
- "One test fails today: it expects the ridgeline team to be exactly on time, while the code forecasts it two weeks early." | tests/test_domain.py:18 | pytest -q: 1 failed, 6 passed, assert -2.0 == 0

## Not run

- The Dockerfile was not built. The commands under Run it were run with Python 3.13, not 3.11.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
