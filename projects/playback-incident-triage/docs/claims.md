# Claims and where they are checked

- "The counters show 6200 events received and 6000 stored." | src/playback_triage/events.py:22 | local run, pressed Send sample stream: 6200 received, 6000 stored
- "Code finds the cause." | src/playback_triage/api.py:1 | src/playback_triage/analysis.py computes incidents; the note route only reads them
- "The model gets the incident's summary line." | src/playback_triage/llm.py:36 | the request body is the system prompt and describe(); read in "Facts sent to the model" on the page
- "A note that ignores the evidence is hidden." | src/playback_triage/llm.py:19 | pytest test_note_off_topic_dropped
- "A retried event counts once." | src/playback_triage/events.py:68 | pressed POST /api/events: added 0, duplicates dropped 1
- "Visitors to one server share the events." | src/playback_triage/api.py:30 | read; one store per app

## Run
pytest -q 15 passed, ruff passed, playback-triage printed three incidents. Try it steps walked on a local server with Chromium.

## Not run
- The live address: there is none (taken down).
- `pip install -e ".[dev]"` was run as `uv pip install -e '.[dev]'` in a fresh virtual environment.

## Pictures
pending

## Unsure
none
