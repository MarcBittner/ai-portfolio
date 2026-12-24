# Claims

Format: "sentence" | file:line | what was run

- "The test builder reads the specification's limits and never the programmed SQL." | src/edcdesk/engine.py:46 | pytest test_draft_build_fails_exactly_the_two_slips_and_cannot_go_live
- "Nothing is written to disk." | src/edcdesk/engine.py:87 | read engine.py and app.py: both databases are :memory:, no file is opened for writing
- "A restart clears them all." | src/edcdesk/engine.py:87 | sessions are a process-local dict; docker restart
