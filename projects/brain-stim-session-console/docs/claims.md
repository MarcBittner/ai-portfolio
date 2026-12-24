# Claims checked

- "a changed or moved copy fails to open" | src/stimconsole/sealed.py:17 | tests/test_device.py::test_sealed_record_rejects_change_and_wrong_context
- "pauses past 5 mm or 10 degrees" | src/stimconsole/device.py:5 | tests/test_device.py
- "A retry does not add a session." | src/stimconsole/db.py ingest | tests/test_api.py::test_offline_session_is_sealed_then_stored_once
- "A lost link does not lose the session." | src/stimconsole/api.py session | tests/test_api.py::test_dropped_link_stops_and_records
