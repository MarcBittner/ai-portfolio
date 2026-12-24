# Claims checked for README.md

The server ran from `make run` and a browser script did the Try it steps. Extra boxes were sent straight to the compare call.

- "Records are grouped by place and time together." | src/engine.hpp:144 | First preset: 21,760 records read. The whole area and week: 1,008,000 read, and the blocks took 4.1 ms against 3.0 ms for the plain read.
- "The first search reads 21,760 of 1,008,000 records." | tests/engine_test.cpp:45 | Read in the comparison table.
- "The packed layout takes half the memory." | src/engine.hpp:246 | The table shows 8.1 bytes a record against 16.1.
- "Vessel numbers above 65,535 do not fit either, and the packed answer is then wrong." | src/engine.hpp:260 | A scratch program stored vessel numbers from 69,000: the packed checksum differed, the other four agreed.
- "Five layouts give the same answer." | tests/engine_test.cpp:37 | The tests pass. The table said yes on five rows for three presets, and for four more boxes: the whole world, a small one, a tiny one and a single point.
- "A library index is the yardstick." | src/engine.hpp:302 | Small box: 0.002 ms against 0.016 ms for blocks. Whole area, days 3 to 6: 12.7 ms against 1.7 to 2.7 ms for the others.
- "It takes 53.3 bytes a record and was the slowest on wide boxes." | src/engine.hpp:302 | Read in the comparison table.
- "A newer search stops the older one." | src/main.cpp:53 | Sent six searches at once with one tab name: five came back cancelled.
- "It finds 3,620 reports from 231 vessels, and two pairs that met." | src/world.hpp:41 | Read in the page.
- "Click the row for V-017 and V-242." | src/world.hpp:41 | Clicked it: both routes were drawn, together from Day 3 01:00 to 01:57.
- "**Limits:** Meetings are not worked out above 600,000 matching records, and the list shows the first 25 pairs." | src/main.cpp:17 | Asked for the whole area and week: 1,008,000 matches and no meetings.
- "Runs the same search on all five layouts" | src/engine.hpp:355 | Counted five rows in the table.
- "The page compares each one with a plain read of the records, and says whether the checksums match." | src/main.cpp:192 | Read in the code: yes or no comes from the checksum. Compared a small box and a box of one point with no records: yes on five rows.
- "It shows the counts beside them." | src/main.cpp:191 | The counts were equal in both boxes, 296 and 0. The page does not compare them.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- The Docker build: no image was built.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
