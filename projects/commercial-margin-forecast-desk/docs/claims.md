# Claims

- "Press **Reset sample data**. The **Pricing and margin** tab shows 25 of 420 quotes flagged and the money at stake." | src/margindesk/models.py:30 | pressed on the live demo in a headless browser: "25 of 420"; same from TestClient GET /api/pricing
- "A quote is judged against deals shaped like it." | src/margindesk/models.py:19 | read the formula; GET /api/pricing returned 25 flags with a fit R2 of 0.95
- "A regression sets the usual discount from volume, channel, segment and product family, and a quote more than five points above it is flagged." | src/margindesk/models.py:13 | FLAG_POINTS = 0.05; test_flags_quotes_above_the_usual_discount passed
- "The account is not part of the model, and the table lists the 12 flags with the most money at stake." | src/margindesk/app.py:56 | GET /api/pricing returned 25 flagged and 12 lines
- "The forecast shows its own error." | src/margindesk/models.py:54 | GET /api/forecast for the four families: model error below last-year error in each
- "To score it, a Holt-Winters model is fitted without the last six months, then tested on them next to the guess \"same month last year\"." | src/margindesk/models.py:48 | read the split; live demo showed both errors for Sensors
- "Claimed and confirmed benefit are counted apart." | src/margindesk/app.py:70 | live demo: confirming moved $280,000 from claimed to confirmed
- "There is no sign-in, so whoever can reach the app can confirm, with an amount chosen in the request." | src/margindesk/app.py:139 | POST /api/portfolio/demand/confirm with amount 100000000 was accepted
- "The old report is retired after the totals match." | src/margindesk/app.py:162 | POST /api/migration/retire before the fix answered 409; on the live demo the button was disabled, then enabled
- "The server runs both queries again and refuses to retire while a month and channel differ by more than a cent." | src/margindesk/app.py:88 | POST /api/migration/retire answered 409 while the totals differed
- "**Include credit notes** swaps in the new query itself, so in this demo the match follows by construction." | src/margindesk/app.py:155 | read the handler: it assigns PLATFORM_SQL to the legacy query

## Not run

- `python3 -m venv .venv`, `pip install -e ".[dev]"` and `pytest -q` were run on a copy of the folder; 6 tests passed. Try it steps 1 to 5 were done on the live demo.

## Pictures

pending

## Unsure

