# Claims

- "Fixed rules set the sleep window and scores." | src/sleepprogram/program/rules.py:85 | pytest passed; the window went from 6 h 30 to 6 h 15 on the page
- "The limit: the window stays put with fewer than 5 nights logged in the last 7." | src/sleepprogram/program/rules.py:89 | test_window_waits_for_enough_nights
- "An immediate retry is saved once." | src/sleepprogram/program/services.py:37 | on the page: sent twice, saved once; test_a_retried_night_is_saved_once
- "Each diary entry and check-in carries a request key." | src/sleepprogram/program/models.py:17 | read the unique fields; same test
- "Small partner groups are withheld." | src/sleepprogram/program/services.py:132 | the CSV showed the small partner with no results
- "A partner with fewer than 5 measured patients shows no results." | src/sleepprogram/program/services.py:10 | partner with 2 measured was withheld
- "Refused entries are counted apart from failures." | src/sleepprogram/program/telemetry.py:45 | test_impossible_night_is_rejected_and_counted_as_rejected_not_failed
- "A night that cannot be true is marked as refused." | src/sleepprogram/program/telemetry.py:45 | same test: success stayed 100
- "All visitors share it, and **Reset sample data** clears it for everyone." | src/sleepprogram/program/seed.py:24 | read reset(); no per-visitor data
- "Known fault: in a current Chromium (version 159), pressing **Outcomes** or **Access health** shows an application error page." | web/app/page.tsx:27 | pressed both in Chromium 159: "u is not a function"; scrollTo returns a promise there, and with that removed both tabs rendered

## Not run

- The live address: this session's network refuses it, so the steps were done in Chromium on a local copy.
- `docker build`: not run.

## Pictures

- `main.webp` and `after.webp` are pending. The older `screenshot.png` is no longer linked.

## Unsure

- That the live address serves this code, and whether it shows the tab fault in a visitor's browser.
