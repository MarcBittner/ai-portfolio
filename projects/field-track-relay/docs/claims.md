# Claims and how they were checked

- "An accepted report is saved before it is sent." | src/relay/store.py:104 | test_queue_survives_a_restart passed; pressed Receive with the link down and the reports stayed queued
- "Beyond 500 browser sessions, the least recently changed ones are deleted." | src/relay/store.py:44 | read the delete statement in _save; not run with 500 sessions
- "A renamed position field is fixed on the page." | src/relay/store.py:113 | set lat_e7, lon_e7 and 10000000 in Chromium, "2 of 2 rejected reports replayed"
- "A position outside the valid range is rejected." | src/relay/adapters.py:43 | divide by 1 rejected both; divide by 1000000000 was accepted and gave latitude 0.345263
- "A thin link has a byte budget, and urgent reports spend it first." | src/relay/store.py:130 | thin send delivered 3 urgent reports; a survey report made of 200 ampersands then blocked a later report, "Sent 0 reports"
- "Three urgent reports go, and the other three wait." | src/relay/store.py:130 | pressed Send over link on Thin in Chromium, "Sent 3 reports (1054 bytes). 3 still queued."
- "All six show as delivered." | src/relay/store.py:133 | Send over link on Up in Chromium, counts read 6 Delivered

- "Under **Adapters**, set the drone detector's **Latitude field** to `lat_e7`, **Longitude field** to `lon_e7` and **Divide by** to 10000000." | src/relay/scenario.py:10 | entered in Chromium; both rejected reports replayed

## Not run

- The live address is blocked by this session's network. Try it steps 1 to 4 and Add note were done in Chromium on a local run.
- Download field report was not pressed in the browser; GET /api/report was read through the test client.
- Tests ran on Python 3.13, not 3.12. The container was not built.

## Pictures

Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

The 500 session limit rests on reading the code.
