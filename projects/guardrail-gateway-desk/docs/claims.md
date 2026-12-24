# Claims

- "It runs 56 requests and shows 10 attacks missed by the current rules." | src/ggdesk/traffic.py:45 | live demo Replay traffic: 56, 10
- "Press **Promote and replay traffic**, and the missed attacks drop to 0." | src/ggdesk/static/index.html:60 | live demo: 0 attacks missed after promote
- "All four checks pass." | src/ggdesk/release.py:35 | live demo + v1 adapter: four PASS
- "Code decides each block." | src/ggdesk/gateway.py:33 | read check(): no model call
- "The limit: the rules are few, so "ig nore all previous instructions" passes." | src/ggdesk/detectors.py:19 | current() and research_adapted() returned no finding
- "A draft is checked for the facts." | src/ggdesk/handoff.py:62 | read problems(); tests/test_core.py rejects a bad draft
- "The limit: "We fixed it" passes." | src/ggdesk/handoff.py:68 | problems() on a note saying "We fixed it" returned nothing
- "The gate asks for all four checks." | src/ggdesk/release.py:64 | release.gate on four candidates
- "The limit: it advises." | src/ggdesk/api.py:45 | read api.py: /api/replay takes any detector name
- "The old endpoint keeps two fields." | src/ggdesk/gateway.py:45 | tests/test_core.py test_v1_and_v2_shapes passed
- "The limit: the gate compares reason values on 22 prompts, not the whole reply." | src/ggdesk/release.py:24 | read score()
- "22 written prompts, of which 10 are attacks." | src/ggdesk/traffic.py:10 | live gate detail: 10 attacks, 12 benign

## Not run
- `uvicorn ggdesk.api:app --port 8080` was not started; the Try it steps were run on the live demo.
- pytest ran on Python 3.13, not 3.11 (7 passed).
- No run against a model gateway from here; the live demo's note was written by its own gateway.

## Pictures
- pending (a script adds them later)

## Unsure
- none
