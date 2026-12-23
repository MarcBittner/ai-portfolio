# spacetime-track-search

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://spacetime-track-search-demo.tanglement.dev

![Two vessels followed across the map, the link chart of who met whom, and the table comparing five index layouts](docs/screenshot.png)

An analyst has a week of position reports and needs to know who was in one area during certain hours, and which of them met. This demo answers that over about a million reports, draws the meetings as a link chart, and shows what each way of storing the records costs in time and memory. All vessels, positions and meetings are invented.

## Try it

1. Open the live link. **West anchorage, night of day 3** is already selected: the line above the map reads 3,620 position reports, and the link chart shows two meetings.
2. Click the row **V-017 and V-242**. The map draws both routes, blue and orange, and circles the place they met.
3. Press **Compare index layouts**. Five rows appear, each with its search time, records read and memory per record. Every row says **yes** under **Same answer**.
4. Press **Whole area, days 3 to 6**. The link chart now joins six vessels through six meetings on different nights.
5. Drag a box on the map. The count, meetings and link chart update for the new area.

The first visit after a quiet spell can take up to a minute while the server wakes.

## Why it is built this way

- **Records are grouped by place and time together.** They are sorted along a 3-D Z-order curve and cut into blocks of up to 256, each with its own bounds. A search skips every block outside the box. On the first preset it reads 21,760 of 1,008,000 records.
- **A packed block stores offsets from its corner.** A record shrinks from 16 bytes to 8. A block is cut early if an offset would not fit in 16 bits, so the answer stays exact.
- **The home-made index is measured against a library.** Boost.Geometry's R-tree is included. It is quick on small boxes and uses over six times the memory of the packed blocks. On wide boxes it is the slowest.
- **A plain time sort stays in the table.** It is nearly as good for short time ranges and beats the blocks when the box covers the whole area.

## Technical details

- C++20: `std::jthread` for parallel block scans, `std::stop_token` so a newer search from the same browser tab stops the older one, `std::ranges` for sorting and binary search.
- Meetings: records are hashed into ten-minute, 100 m cells, so only neighbours are compared.
- Server: cpp-httplib, fetched at build time and checked by hash. The page is plain HTML and canvas.
- Tests: all five layouts return the same records on 100 random boxes, on 1 and 4 threads, including data too wide for 16-bit offsets; a stopped search reports that it was cancelled; every planted meeting is found.
- Not included: a desktop interface, COM or .NET, live data feeds, updates to an index after it is built, real coordinates or map tiles.

Build, test and run on port 8080:

```sh
docker build -t trackd . && docker run --rm -p 8080:8080 trackd
```
