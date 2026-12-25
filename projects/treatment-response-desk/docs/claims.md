# Claims

Paths are inside this project. "Run copy" is a copy installed with `pip install -e ".[dev]"` on Python 3.13.

- "The response rule is written on screen." | src/trdesk/static/index.html:20 | live page
- "The limit: the same held-out patients choose the sources and report the scores." | src/trdesk/model.py:74 | read the code: one split
- "The adjusted comparison is shown beside the true effect." | src/trdesk/measure.py:78 | live: pressed Compare the two ways
- "The limit: here the adjusted figure is 15.1 points against a true 9.9, and it cannot correct for what was not recorded." | src/trdesk/measure.py:86 | live: +15.1 pts and +9.9 pts
- "The limit: it does not switch by itself, and its alert share is held at 5% by resetting its cut on that data." | src/trdesk/model.py:153 | live: fallback 5%; read the code
- "Up to eight held-out patients by four-week risk, with reasons" | src/trdesk/api.py:56 | live: eight rows
- "Data: 1800 simulated patients over 26 weeks, with a fixed random seed." | src/trdesk/data.py:35 | read the code
- "Groups symptom courses into five clusters" | src/trdesk/model.py:170 | live: five rows
- "Response is a sustained drop from the patient's own starting score: at the standard threshold, 50% on the MADRS scale and 30% on BPRS." | src/trdesk/measure.py:19 | test_response_definition passes; page text read live
- "The limit: missed visits can fall between the two readings, and a carried-forward score can count twice." | src/trdesk/measure.py:25 | read the loop; second reader reproduced both
- "Wearables and voice ship only if the low end of their gain range is above 0.005." | src/trdesk/model.py:88 | live table: wearables ships, voice held back
- "The feature query reads that week and earlier." | src/trdesk/pipeline.py:14 | test_features_never_use_a_later_week passes
- "The limit: the simulator builds sleep values from later severity, and the event label looks ahead." | src/trdesk/data.py:71 | read the simulator and the query
- "Not measurable: under the observed-visits rule, a patient who missed the last two visits is left out of the response rate." | src/trdesk/measure.py:34 | read the code; live table shows Not measurable counts

## Not run

- Docker build: no Docker here.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
