# Storm warning impact map

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://storm-warning-impact-map-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostGIS](https://img.shields.io/badge/PostGIS-4169E1?logo=postgresql&logoColor=white)](https://postgis.net/)

A weather forecaster has minutes to decide where a flood or thunderstorm warning goes. This
map takes river and storm readings, says when a hazard has no warning yet, and estimates who is
inside an area before the warning is issued.

**Live demo: [storm-warning-impact-map-demo.tanglement.dev](https://storm-warning-impact-map-demo.tanglement.dev)**

The region, the readings, the people and the places are invented.

![The map with a suggested flood area and the sites inside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storm-warning-impact-map/docs/main.webp)

## Try it

1. Press **Reset sample data**. The clock reads 14:00 and the banner reads "No unwarned hazard in the latest readings."
2. Press **Receive next readings** twice. At 14:30 the banner asks for a flash flood warning and a severe thunderstorm warning, and **Messages the feed rejected** lists an impossible water level and a late message.
3. With **Flash flood** selected, press **Suggest area**. A corridor appears along the river with a people estimate and six sites, including Carver General Hospital. Press **Issue warning**. It appears under **Warnings** as active.
4. Select **Severe thunderstorm** and press **Suggest area**. Each site now shows about how many minutes until the storm arrives.
5. Press **Draw area**, click four corners on the map in order, and read the numbers for your own shape. Press **Finish drawing**, then **Cancel** on the flood warning to withdraw it.

The demo is shared, so another visitor's clicks can change what you see.

## What it does

| Part | What it does |
|---|---|
| Banner | Names a kind of hazard in the latest readings while no warning of that kind is active |
| Map | Counties, the river, gauges, sites, the storm cell and active warnings |
| New warning | A suggested or hand-drawn area, its sites, its counties and people estimate, and how long it lasts |
| Warnings | Issued warnings with their status, and a button to cancel an active one |
| River gauges | Water level, change in one hour and a chart for the chosen gauge |
| Messages the feed rejected | Readings that failed a check, with the reason |

## Why it is built this way

- **One database does the map arithmetic.** PostGIS computes intersections, areas and distances for the side panel, the warnings table and the GeoJSON feed. The limit: people are estimated as if each county's population were spread evenly over it, and a county with under 0.5% of its area inside is left out.
- **The suggestion is a stated rule, and a person issues it.** A flood area is a corridor along the river from the gauges at action stage. A storm area is the cell's path for the next 45 minutes. Neither is a forecast model.
- **A bad reading is listed, not plotted.** A reading is rejected if the gauge is unknown, the time is stale, the level is outside 0 to 60 feet, or it jumps by more than about 6 feet. A wrong value that passes these checks is accepted.
- **The server refuses some bad areas.** It refuses edges that cross, an area that does not touch the region, one over 6,000 square kilometres, and a new warning more than half covered by one active warning of the same hazard. An area only partly inside the region is accepted.

![The list of rejected feed messages beside the river gauges](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storm-warning-impact-map/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React and Leaflet] -->|JSON| A[FastAPI]
  F[Scripted readings] --> C[Reading checks]
  C --> D[(PostgreSQL with PostGIS)]
  A --> C
  A --> D
  A -->|GeoJSON| M[Other map tools]
```

## Stack

| Layer | Choice |
|---|---|
| Screen | React 18, TypeScript and Leaflet, built with Vite, with no outside map tiles |
| Server | Python 3.11 and FastAPI |
| Data | PostgreSQL with PostGIS, queried through psycopg |
| Tests | pytest, with the API tests on a real PostGIS database, and Vitest for the screen logic |

## Run it

Needs Docker, Node 22 and Python 3.11 or newer. Run these from this folder.

```bash
docker run -d --name stormdesk-db -e POSTGRES_PASSWORD=pg -p 5432:5432 postgis/postgis:16-3.4 # wait a few seconds for it to start
export DATABASE_URL=postgresql://postgres:pg@localhost:5432/postgres
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
cd web && npm ci && npm test && npm run build && cd ..
.venv/bin/python -m stormdesk   # http://localhost:8080
```

## Technical details

- **Data:** the afternoon is a script of 15 minute steps from a fixed scenario. The tables are dropped and rebuilt when the server starts and on **Reset sample data**.
- **Visitors:** there is no sign-in. Visitors share one database.
- **Feed:** active warnings are served as GeoJSON at `/api/warnings.geojson`. The API is documented at `/docs`.
- **Deployment files:** `deploy/` holds Kubernetes manifests and an Argo CD application. A test checks that the Service port matches the Deployment and that the readiness path is `/health`. The files have not been applied to a cluster.
- **Container:** the Dockerfile puts the app and its own database in one image. Set `DATABASE_URL` to use another database.
- **Limits:** the demo stores at most 40 warnings until a reset. Not included: real weather feeds and a formal accessibility audit.
