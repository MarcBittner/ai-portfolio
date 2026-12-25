# Claims

- "Ages in months, dose counts and minimum gaps between doses are plain rules in `rules.py`." | src/well_visit/rules.py:28 | ./run.sh test (10 passed); live page, Leo: HepB dose 3, two screenings, flag 60 to 8
- "Code decides what is due." | src/well_visit/api.py:58 | live page: the due list appears before any model button is pressed
- "Limit: the schedule covers seven vaccine series and four screenings, simplified, and knows only what the chart records." | src/well_visit/rules.py:5 | counted the SCHEDULE and SCREENINGS tables
- "A model draft is checked before you see it as the note." | src/well_visit/note.py:69 | tests/test_core.py and test_api.py bad model draft; live: added "MMR today, give 5 ml of syrup", blocked with both reasons
- "Sending checks the text again." | src/well_visit/api.py:73 | live: send without approval blocked; edited note blocked
- "The rules are scored on the page." | src/well_visit/evals.py:7 | live table: 15, 4, 7, 2 found, 0 missed, 0 added
- "Six charts carry hand-written expected results, and the table counts what was found, missed or wrongly added." | src/well_visit/data.py:14 | page shows "6 invented charts"
- "Outbox: the last 50 sent notes stay in memory and are lost on restart." | src/well_visit/api.py:82 | read the code

## Not run

- None of the Try it steps. They were run on the live address on 2026-12-25. The live model draft was accepted, so a refusal was not seen live; the test with a stubbed model covers it.

## Pictures

pending

## Unsure

none
