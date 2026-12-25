# Claims

- "The server decides the pause." | src/stimconsole/device.py:88 | pytest tests/test_device.py; live run paused at pulse 240.
- "The device code checks the coil after a command and on each tick while running, and pauses past 5 mm or 10 degrees." | src/stimconsole/device.py:88 | Live run: auto-paused at 8.3 mm.
- "The limit: the device is a simulation that ticks about five times a second, so real hardware would need this in firmware." | src/stimconsole/api.py:17 | TICK = 0.2.
- "Start and resume ask for 3 mm and 5 degrees, which leaves a gap before the next pause." | src/stimconsole/device.py:6 | pytest tests/test_device.py.
- "A record is sealed before it is stored for upload." | src/stimconsole/db.py:96 | Live Cloud sync showed only ciphertext preview.
- "It is encrypted with AES-256-GCM and bound to its workspace and record id, so a changed copy fails to open." | src/stimconsole/sealed.py:17 | Live "Send tampered copy": rejected.
- "The limit: the key lives in the server process, and a restart deletes records still waiting." | src/stimconsole/db.py:23 | Read init() and sealed.py.
- "A resent record does not add a session." | src/stimconsole/db.py:123 | Live "Send again": duplicate.
- "The limit: two records with different ids count as two sessions." | src/stimconsole/db.py:123 | Read ingest(): conflict only on the key.
- "A closed browser link stops the session." | src/stimconsole/api.py:159 | pytest test_dropped_link_stops_and_records.
- "Patient P-1042 now has 16 sessions, with your score on the chart." | src/stimconsole/seed.py:6 | Live steps: 14 seeded, then 15 with score 10, 16 stopped early.
- "A device keeps about 30 records and drops the oldest, even if it is still waiting." | src/stimconsole/db.py:102 | Read the delete in queue().
- "A score outside 0 to 27, or with a fraction, is dropped without a message." | src/stimconsole/api.py:92 | Read parse_score().

## Not run

- docker build and docker run: no Docker daemon here. The app's tests ran against a local PostgreSQL 16.
- Try it step 5 "Reset sample data": pressed on the live page, result not read back.

## Pictures

- Pending.

## Unsure

- tests/test_api.py::test_dropped_link_stops_and_records failed in one run of several; the others passed 9 of 9. It did not happen against a running server.
