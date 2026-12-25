# Claims

- "A display flaw shows failure text under some ticks." | src/gate/domain.py:104 | live page, Run it on the clean stub: ticked "appears in both reads" rows show "is not in both"
- "Monthly income is 6,250.01, with a list of ticked checks." | src/gate/domain.py:68 | live page: monthly_income 6250.01, seven ticks
- "Five made-up stubs, including a semi-monthly one and an unreadable one" | src/gate/domain.py:28 | live /health says cases 5
- "Five hand-written wrong answers to send through the checks" | src/gate/domain.py:126 | `python -m gate.evaluate`: five bad proposals, each rejected
- "A model proposal is marked verified only if its figures match the code's." | src/gate/domain.py:94 | stand-in gateway with monthly_income 6250.0: rejected; with note "99,999.00" and an extra key: accepted, as the limit says
- "Gross pay needs two matching reads." | src/gate/domain.py:58 | live page, scanned stub: gross and income null; the text-layer bad proposal rejected
- "Year-to-date must fit the pay period." | src/gate/domain.py:63 | live page, year-to-date case: no income; local truth() with differing year-to-date lines gave income 6250.01 with no flag
- "When both reads give the same year-to-date, a gap over 1% from gross pay times the period number blanks income." | src/gate/domain.py:18 | as above
- "Some failed model calls fall back to the code's answer." | src/gate/engine.py:63 | stand-in gateway: no JSON, offline tier, gateway unset each showed the code's answer; flags=5 and gross_period=[1] gave HTTP 500, as the limit says
- "Periods per year: weekly 52, biweekly 26, semi-monthly 24, monthly 12." | src/gate/domain.py:17 | read in code

## Not run

- All five Try it steps were done on the live address in a headless Chromium.
- `uvicorn` was run on port 8103, not 8080. The venv was in a scratch folder, not `.venv`, with Python 3.13.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are made later by a script.

## Unsure

- None.
