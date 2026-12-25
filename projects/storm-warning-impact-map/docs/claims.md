# Claims

Checked against the code and a local run with `postgis/postgis:16-3.4` unless it says live.

- "One database does the map arithmetic." | src/stormdesk/analysis.py:39 | POST /api/impact and /api/warnings on a local run
- "PostGIS computes intersections, areas and distances for the side panel, the warnings table and the GeoJSON feed." | src/stormdesk/analysis.py:151 | read warnings(), which calls impact(); state() and the GeoJSON route use warnings()
- "The limit: people are estimated as if each county's population were spread evenly over it, and a county with under 0.5% of its area inside is left out." | src/stormdesk/analysis.py:60 | tests/test_api.py half-county case, passed
- "The suggestion is a stated rule, and a person issues it." | src/stormdesk/analysis.py:82 | live: Suggest area only fills the panel; Issue warning stored it
- "A flood area is a corridor along the river from the gauges at action stage." | src/stormdesk/analysis.py:87 | live at 14:30
- "A storm area is the cell's path for the next 45 minutes." | src/stormdesk/analysis.py:107 | live at 14:30
- "Neither is a forecast model." | src/stormdesk/analysis.py:82 | read suggest()
- "A bad reading is listed, not plotted." | src/stormdesk/db.py:31 | live: 99.9 ft and late message listed; pytest
- "A reading is rejected if the gauge is unknown, the time is stale, the level is outside 0 to 60 feet, or it jumps by more than about 6 feet." | src/stormdesk/scenario.py:75 | pytest tests/test_scenario.py, passed
- "A wrong value that passes these checks is accepted." | src/stormdesk/scenario.py:85 | read check_reading()
- "The server refuses some bad areas." | src/stormdesk/analysis.py:33 | local POSTs
- "It refuses edges that cross, an area that does not touch the region, one over 6,000 square kilometres, and a new warning more than half covered by one active warning of the same hazard." | src/stormdesk/analysis.py:135 | local POSTs: crossing, outside, 10,386 km2 gave 422; repeat gave 409
- "An area only partly inside the region is accepted." | src/stormdesk/analysis.py:43 | local POST of an area straddling the west edge gave 200

## Not run

- `docker run` with the published port 5432,: the database was run with another container name and port.
- `docker build` of the Dockerfile.

## Pictures

Pending; a script adds them.

## Unsure

None.
