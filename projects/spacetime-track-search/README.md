# Spacetime Track Search

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://spacetime-track-search-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![g++](https://img.shields.io/badge/g%2B%2B-C%2B%2B20-00599C?logo=cplusplus&logoColor=white)](https://isocpp.org/)
[![Boost](https://img.shields.io/badge/Boost-F7901E)](https://www.boost.org/libs/geometry/)

An analyst has a week of ship position reports and needs to know who was in one area during
certain hours, and who met whom. This app answers that over about a million reports, and
compares five ways of storing them by speed and memory.

**Live demo: [spacetime-track-search-demo.tanglement.dev](https://spacetime-track-search-demo.tanglement.dev)**

All vessels, positions and meetings are invented.

![The map with a search box, and a chart of which vessels met](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spacetime-track-search/docs/main.webp)

## Try it

1. Open the page. **West anchorage, night of day 3** is already chosen. It finds 3,620 reports from 231 vessels, and two pairs that met.
2. Click the row for V-017 and V-242. The map draws both routes and circles the place where they met.
3. Press **Compare index layouts**. Five rows show the time, records read and memory of each layout, and whether it gave the same answer.
4. Press **Whole area, days 3 to 6**. The chart now joins six vessels through six meetings.
5. Drag a box on the map. The count, the meetings and the chart change to fit it.

## What it does

| Part of the page | What it is for |
|---|---|
| From, To and Index | Set the days and hours, how close counts as a meeting, the index and the number of threads |
| Area | The map: drag a box to search it, or follow two vessels |
| Link chart | Vessels that stayed together, and a list of the pairs |
| Compare index layouts | Runs the same search on all five layouts |

## Why it is built this way

- **Records are grouped by place and time together.** They are cut into blocks of up to 256, and a search skips the blocks outside its box. The first search reads 21,760 of 1,008,000 records. A box over the whole area and week skips nothing, and the blocks give no gain.
- **The packed layout takes half the memory.** Each record is stored as its distance from the corner of its block, in 8 bytes instead of 16. A block is cut early if a distance would not fit. Vessel numbers above 65,535 do not fit either, and the packed answer is then wrong.
- **Five layouts give the same answer.** The page compares each one with a plain read of the records, and says whether the checksums match. It shows the counts beside them. This holds for the sample data, whose vessel numbers stay under 400.
- **A library index is the yardstick.** The Boost R-tree was the fastest on a small box here. It takes 53.3 bytes a record and was the slowest on wide boxes. Times depend on the machine.
- **A newer search stops the older one.** This works within one browser tab, and only while the older search is still reading records. A layout comparison runs to the end.

![The five layouts compared on one search](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spacetime-track-search/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page: map and chart] --> S[HTTP server]
  W[Generated reports] --> I[Five index layouts]
  S -->|box, days, layout| I
  I -->|matching records| M[Meeting search]
  M --> S
```

## Stack

| Layer | Choice |
|---|---|
| Engine | C++20 with standard threads |
| Library index | The R-tree from the Boost geometry library |
| Server | cpp-httplib, fetched by the Makefile and checked by hash |
| Page | One HTML file with a canvas |
| Tests | One C++ program |

## Run it

Needs a C++20 compiler, make, curl and the Boost headers.

```bash
cd projects/spacetime-track-search
make test
make run
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

- **Privacy:** there is no sign-in, and the server stores no searches.
- **Meetings:** two vessels meet if they come within the chosen distance in at least three separate ten-minute periods. Only reports in the same or a neighbouring grid cell are compared. A meeting that falls between two periods may count for less than its full length.
- **Limits:** Meetings are not worked out above 600,000 matching records, and the list shows the first 25 pairs. Records are fixed once the server has started.
- **Timing:** the comparison runs each search five times and shows the middle value.
- **Data:** made at start from a fixed seed: 400 vessels over 7 days, one report each 4 minutes, with six planted meetings.
- **Tests:** the five layouts must agree on 100 random boxes, with 1 and 4 threads, including data too wide for 16-bit distances. A stopped search must say so, and the planted meetings must be found.
- **Not included:** live feeds, real coordinates, map tiles and saved searches.
