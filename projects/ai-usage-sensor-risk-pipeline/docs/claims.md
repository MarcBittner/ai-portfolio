# Claims checked
- "It is blocked at risk 100." | src/usage_sensor/pipeline.py:103 | sent sample e04 through Pipeline.ingest: block, score 100
- "The other tenant approves that tool, so it only coaches, at risk 70." | src/usage_sensor/data.py:31 | sample e04 with tenant devshop: coach, score 70
- "it is coached as an unlisted app" | src/usage_sensor/detect.py:136 | sample e09: coach, score 35, source heuristic, no app
- "Known apps and clear traffic need no model." | src/usage_sensor/detect.py:130 | e02, e04, e09 classified by signature or heuristic with no gateway set; e14 went to review
- "The model picks from a fixed set." | src/usage_sensor/detect.py:124 | read the branch; ran tests/test_core.py model accept and reject cases, 30 tests passed
- "Score and decision are plain code." | src/usage_sensor/pipeline.py:103 | ran samples for both tenants; python -m pytest: 30 passed
- "Coaching wording is checked before it is shown." | src/usage_sensor/coach.py:13 | read validate() and coach_ep; ran the coach validator tests
- "it is under 5 or over 45 words" | src/usage_sensor/coach.py:15 | literal
- "the first 12 characters of the payload" | src/usage_sensor/api.py:71 | literal
- "Matches are replaced before the first 160 characters are stored." | src/usage_sensor/pipeline.py:67 | redact() on ten inputs; some were replaced, spaced or nine-digit numbers and a ghp_ token were not
- "Each tenant keeps its last 500 decisions." | src/usage_sensor/pipeline.py:18 | literal

## Not run
- Try it steps in a browser: no live address; samples run through the pipeline code instead.

## Pictures
- Pending, added by script.

## Unsure
- None.
