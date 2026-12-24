# Map layer intake desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://map-layer-intake-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react)](https://react.dev/)
[![Leaflet](https://img.shields.io/badge/Leaflet-199900?logo=leaflet&logoColor=white)](https://leafletjs.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Offices send lists of places for a public map, some in the wrong coordinate system. The dots can
look right and still be a street away, so the wrong people get warned. This app works out how to
read each file, shows who would have been missed, and holds what it cannot settle.

**Live demo: [map-layer-intake-desk-demo.tanglement.dev](https://map-layer-intake-desk-demo.tanglement.dev)**

Facilities, numbers and flood zone are invented. Roads, river and counties are public US Census data.

![A file labelled in degrees that holds feet, next to the evacuation zone](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/map-layer-intake-desk/docs/screenshot.png)

## Try it

1. **Care homes** is open. Its label says degrees, but the numbers are State Plane feet, so nothing can be drawn. Press **Correct and add 5 sites, hold 1**. The held site has two digits swapped.
2. Press **Next file: Clinics**. The points look right but sit 95 m off, because they are in NAD27. The map shows Eastfield Dialysis move into the zone. Press **Correct and add 6 sites**.
3. Press **Next file: Shelters**. These errors point in different directions, so there is no button to correct them. Press **Mark as returned to sender**, **Load the corrected file**, then **Accept and add 4 sites**.
4. Press **Next file: Water sites**. Two readings fit. Press **Correct and add 6 sites, hold 1**: only the site whose answer depends on the choice waits. Press **It is NAD27 longitude and latitude**.
5. Press **Check your own file**, then **Fill in an example from Texas** and **Check this file**.

## What it does

| Part | What it does |
|---|---|
| Files sent in | The state of each office file, and the finding in one line |
| Map | The points as sent and as corrected, with the zone |
| Each point in this file | The result for each point, with the distance to the zone edge and its uncertainty |
| Readings tried | How the closest coordinate systems compare: points in the area, offset, scatter |
| Evacuation list | Who to tell to leave, from accepted files, with a margin you can change and a CSV download |

## Why it is built this way

- **The label is a claim, not proof.** The app tries longitude and latitude in NAD83 and NAD27 with common slips, Web Mercator, and the State Plane, UTM and statewide systems that touch the county. A reading fits when 80% of the points land in the area and the sites already on the map agree within 15 m. With fewer than three such sites, only the area is tested.
- **One shift can be corrected, scatter is sent back.** A wrong coordinate system moves points together. The app takes the median offset from known sites and the scatter around it. Large scatter gets no correction.
- **Doubt holds a point only when it matters.** If two readings fit, each point is decided under both. The same answer twice goes on the list; the rest wait for a person.
- **The edge has a width.** Uncertainty comes from the scatter measured in that file, at least 5 m, or 15 m with fewer than three known sites. A point inside that band is marked too close to call.
- **The map has a text twin.** Results on the map are also in tables that work with a keyboard, and each result has a shape as well as a color. Automated axe checks cover the four sample files, without contrast. Not tested with a screen reader.

![A clinic that moves across the zone edge once NAD27 is recognised](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/map-layer-intake-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[CSV, GeoJSON or ArcGIS JSON] --> P[Parser]
  P --> R[Candidate readings: proj4 and NADCON grid]
  R --> C[Check against county and known sites]
  C --> S[Decide each point against the zone]
  S --> M[Leaflet map and tables in React]
  A[FastAPI] -->|page, map data| M
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 19, Leaflet, Vite |
| Coordinates | `proj4`, NOAA's NADCON shift grid, own code for distance and point in polygon |
| Server | Python 3.11, FastAPI, serving files only |
| Tests | Vitest, `axe-core`, pytest |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn intakedesk.main:app --port 8080
```

## Technical details

- **Privacy:** checks run in the browser. A file you open stays in that tab's session storage and is not sent to the server.
- **Second opinion:** `tools/make_samples.py` makes the sample files and the expected answers with PROJ and shapely, apart from the app. The tests compare NAD27 shifts, 367 projected systems and the final list with those answers.
- **Limits of the reading:** points only, lower 48 states, 5,000 points or 2 MB for a file. WGS 84 and NAD83 count as one, about 2 m apart. Readings within 5 m of each other also count as one.
- **Known gaps:** the zone is fixed. A file of yours more than 5 km from it stays off the list; download its corrected points instead. County outlines are simplified, so 2 km of slack is allowed.
- **Not included:** sign-in, shared work, lines, polygons, heights, sending the note.
