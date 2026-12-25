# Claims and where they come from

- "The verdicts are decided inside the database." | src/farmcheck/schema.sql:57 | read check_farm_list; report() selects from results
- "The page and the CSV read results stored by one PL/pgSQL function." | src/farmcheck/db.py:75 | pytest 11 passed on a local PostGIS; downloaded CSV matched the page
- "Limit: the raw text is parsed and repaired in Python first." | src/farmcheck/ingest.py:61 | read parse_row
- "Rule numbers are rows in a table." | src/farmcheck/schema.sql:5 | read rule_sets
- "A stored list has results under both rule sets, so you can see which farms change." | src/farmcheck/db.py:66 | switched to the draft rules: F-016 showed "was Ready"
- "Limit: the two sets are written in the code, and no screen edits them." | src/farmcheck/db.py:11 | read app.py: no route writes rule_sets
- "Three coordinate repairs are noted on the row." | src/farmcheck/ingest.py:55 | sample rows F-007, F-008, F-009 each listed its repair
- "Comma decimals, swapped latitude and longitude, and an open polygon ring are fixed and listed as the row is read." | src/farmcheck/ingest.py:81 | same run
- "A swap is undone only when every point then falls inside the stated country. Limit: trimmed spaces, an upper-cased country code and a shortened farmer reference are not listed." | src/farmcheck/ingest.py:64 | read parse_row: no note is added for these
- "Forest loss is checked on a circle around a point." | src/farmcheck/schema.sql:51 | read farm_footprint
- "The circle has the declared area, so forest loss near the point counts." | src/farmcheck/schema.sql:51 | F-003 is a point and is flagged by a detection 40 m north
- "Limit: a real plot is rarely round, and under the current rules a point with no area is drawn as one hectare." | src/farmcheck/schema.sql:51 | coalesce(area_ha, 1); a pasted point with no area was marked needs fixing
- "On the sample list, a drawing with nearby forest loss, the eight checks and the row's fields" | src/farmcheck/static/app.js:65 | traced F-007 in Chromium: eight check rows
- "The eight checks are: row can be read, shape is valid, inside the stated country, coordinate precision, polygon for large plots, declared area, overlap, and forest loss." | src/farmcheck/schema.sql:87 | read the VALUES list
- "You see 9 Ready, 7 Needs fixing and 2 Forest loss flag, and farm F-003 is traced, with a drawing of its plot and each check." | src/farmcheck/static/app.js:91 | pressed the button in Chromium
- "F-016 moves from ready to a forest loss flag, and the counts become 8, 7 and 3." | src/farmcheck/db.py:13 | selected the draft rules in Chromium
- "The 20 newest pasted lists are kept." | src/farmcheck/db.py:16 | after 25 uploads 20 remained
- "Limits: 200 farms per list and a request of about 200 KB." | src/farmcheck/app.py:9 | 201 rows gave 422; a 200,000 character cell gave 413
- "Anyone can read a pasted list by its number, so paste invented data only." | src/farmcheck/app.py:60 | read the route: no check of who asks
- "Data: about 30,000 invented detections with a GiST index." | src/farmcheck/db.py:46 | the query plan page said 29,989
- "Country codes are CO, HN, ET and PE, and a country is a rectangle, not its real border." | src/farmcheck/ingest.py:8 | code XX gave "unknown country code XX"

- "A swap is undone only when every point then falls inside the stated country." | src/farmcheck/ingest.py:76 | read parse_row; a second reader pasted a swapped point with country XX and it was not swapped
- "**Crossed polygons:** some make an upload fail, or stop the trace of farms nearby." | src/farmcheck/static/app.js:50 | a second reader saw a 500 on upload of two such polygons, and failed traces near one

- "A row stops at its first read error, skipping later repairs." | src/farmcheck/ingest.py:62 | read parse_row: one try block; a second reader pasted a bad area with comma decimals and nothing was listed
- "The country check uses the bare point." | src/farmcheck/schema.sql:106 | a second reader pasted a point whose circle crossed the edge: country passed

## Not run

- The Try it steps on the live address: this session's network refuses that host. All five were run in Chromium against a local server with PostgreSQL 16 and PostGIS.
- The two docker commands: no Docker daemon in this session.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
