# When did your county have the most people?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://when-your-county-peaked.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react)](https://react.dev/)
[![D3](https://img.shields.io/badge/D3-F9A03C?logo=d3&logoColor=white)](https://d3js.org/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Most US counties had more people once than they have now, yet most Americans live in a county that
has never been bigger. This page shows both in one picture of 3,143 marks, and lets you find your own county.

**Live demo: [when-your-county-peaked.demo.tanglement.ai](https://when-your-county-peaked.demo.tanglement.ai)**

US Census counts, 1900 to 2020.

![A map of every US county colored by the census when it had the most people](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/when-your-county-peaked/docs/screenshot.png)

## Try it

1. Type `jewell` in **Find your county** and press Enter. A ring marks the county, with the sentence "Jewell County, Kansas had the most people in 1900 or before: 19,420. In 2020 it had 2,932." and its counts as one line.
2. Press **Pile counties by decade**. Each county leaves the map and becomes a dot in the pile for its largest census. The 2020 pile holds 1,237. Your county keeps its ring.
3. Scroll down. Each dot takes the size of its people in 2020. The last pile holds 76.5 in 100 Americans. The counties that were largest by 1950 hold 6.8 in 100.
4. Press **Start over**. The map returns as on the first visit.

**Take the 4-step tour**, on the first screen, walks the same four stops.

## What it does

| Part | What it does |
|---|---|
| Three shapes | Map, piles by census, piles sized by people. Scrolling back undoes each change |
| Find your county | A ring, a name, one sentence, an enlarged outline and the county's rank by people |
| Years under the picture | Color key and time axis. Press one to keep only its counties on the map |
| Pick a state | Its counties stay colored, on the map and in the piles |
| Below the picture | The finding in words, a check against the Census Bureau, and a table of all counties to sort and filter |
| The address | Holds the county, state, year and step, so a link opens the same view |

## Why it is built this way

- **One county is one mark.** The same mark goes from outline to dot with the same color. The outline's own points travel to a circle, so nothing is swapped. A test takes 50 counties through all three shapes and back.
- **Borders are checked.** A county that was cut in two can look abandoned. The build reads, from a scanned Census book, since when each county's borders have changed little. It reads 3,120 dates. Counting only the censuses since that date, 1,889 of them are still past their largest. Such a county gets an open ring and a sentence.
- **The morph runs on the graphics processor.** One canvas holds the marks, and a WebGL shader moves them. Without WebGL, a slower 2D drawing is used.
- **It works without a mouse.** The picture is one tab stop. Arrows go from state to state, Enter goes into counties, Escape comes out, and each stop is read aloud. A tap takes the nearest county.
- **Motion can be turned off.** With "reduce motion" set, there are three still pictures that fade into each other.

![The counties piled over the census when each had the most people](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/when-your-county-peaked/docs/detail.png)

## Who runs it this way

- The [Census Bureau](https://www.census.gov/library/stories/2021/08/more-than-half-of-united-states-counties-were-smaller-in-2020-than-in-2010.html) reported that less than half of the 3,143 counties grew from 2010 to 2020, while most metro areas did.
- [Object constancy](https://bost.ocks.org/mike/constancy/): a mark that stands for one thing can be followed through a change of chart.
- [W3C on complex images](https://www.w3.org/WAI/tutorials/images/complex/): give both a short and a long description.
- [W3C on animation from interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html): let people turn motion off.

## Architecture

```mermaid
flowchart LR
  S[Public Census files and shapes] --> B[build.py: count, join, lay out piles]
  B --> J[atlas.json]
  J --> F[FastAPI]
  F --> P[React page]
  P --> C[One canvas: WebGL or 2D]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React, TypeScript, Vite, d3-geo, d3-scale, d3-interpolate, earcut |
| Data work | Python, pdfplumber for the scanned book |
| Server | FastAPI and Uvicorn |
| Tests | pytest, Vitest, ruff |
| Container | Docker, Python slim |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/when-your-county-peaked
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build && npm test)   # the build is committed in src/countypeak/static
pytest
python -m countypeak
```

Then open http://localhost:8080. To count again from the sources: `pip install -e ".[data]"` and `python -m countypeak.build`.

## Technical details

- **Privacy:** no sign-in, no cookies, nothing typed is stored.
- **Data:** addresses, dates and SHA-256 sums are in `data/sources.json`. A few garbled border dates were read by eye and are listed in `partiv.py`.
- **Check:** 1,489 counties grew from 2010 to 2020 here, against the Bureau's 47 percent.
- **First load:** about 460 KB, fonts and data included.
- **Frames:** scrolling through all three shapes in headless Chromium with the processor slowed four times, on an
  Apple M3 Pro with its graphics processor: all 302 frames came within 33 ms (median 8 ms) at 1280 and 390 px.
  With no graphics processor, where WebGL runs in software, the morph stutters.
- **Assumptions:** "past its peak" means the largest of 13 counts. A tie takes the later census. 1900 stands for 1900 or before.
- **Left out:** why people moved, forecasts, a second data set and Puerto Rico, which these files lack.
- **Main choice:** a hand-written canvas. SVG with one element for each county was not taken, as it is too heavy to move.
- **At ten times the size:** send counts in a binary file, lay out piles with a faster method and drop the 2D fallback.
- **People's data:** only published totals for counties. No personal data is held.
