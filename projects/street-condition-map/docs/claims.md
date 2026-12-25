# Claims

- "The city, Brightwater, and its 930 sightings are invented." | src/street_condition_map/data.py:40 | live page header showed 930
- "The model proposes a query, and code checks it." | src/street_condition_map/api.py:84 | live model run; pytest 24 passed
- "The reply is read as a query with a fixed set of fields." | src/street_condition_map/query.py:35 | read validate()
- "An unknown field name, an unknown word or a number out of range is rejected, and the keyword parser reads the question instead. An empty name or list counts as no filter, and a wrongly shaped value can cause a server error." | src/street_condition_map/query.py:39 | local validate() calls with an unknown field, radius 5000 and an unknown category
- "The limit: a valid query can still misread the question." | src/street_condition_map/api.py:93 | read model_spec()
- "The query model sees the question, not the sightings." | src/street_condition_map/api.py:85 | read model_spec(): only nl.SYSTEM and the question are sent
- "It does not write SQL." | src/street_condition_map/query.py:108 | to_sql() is built from the validated query
- "The call that words the answer gets the question and some of the counts." | src/street_condition_map/narrate.py:42 | read prompt()
- "Numbers in the wording are checked." | src/street_condition_map/narrate.py:35 | tests/test_core.py passed
- "Each run of digits in the model's text must be a number the query computed, or 1, 2 or 3, or the wording is rejected." | src/street_condition_map/narrate.py:21 | read allowed() and NUM
- "Numbers spelled as words are not checked, and a real count used for the wrong thing passes." | src/street_condition_map/narrate.py:6 | read NUM and check()
- "Some requests are refused before any model call." | src/street_condition_map/api.py:105 | live: fourth suggestion refused, nothing ran
- "It can refuse an innocent question that uses one of them, and a request worded another way gets through, though the service has no way to change the data." | src/street_condition_map/nl.py:19 | local: "how many potholes did residents call in" refused, "wipe the pothole records" not refused
- "18 labelled questions, correct counts for each field and two known gaps" | src/street_condition_map/evalrun.py:1 | live: Show the eval; local evalrun exit 0
- "Hexagon bins at three zoom steps and single sightings at the fourth" | src/street_condition_map/tiles.py:12 | live walk zoomed to points
- "the hexagons measure 320, 160 and 80 metres from centre to corner." | src/street_condition_map/geo.py:12 | live zoom line showed 320, 160 and 80 m

## Not run

- `uvicorn` on port 8080: run on another port.
- The Docker image build.
- A question typed by hand on the live page: only the suggested ones were used.

## Pictures

Pending; a script adds them.

## Unsure

None.
