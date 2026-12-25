# Nodal price explorer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://nodal-price-explorer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Wholesale power has a different price at each point on the grid, and it can jump within
minutes. This app shows where power is expensive now, what part of the price causes it, and
how far it is from the price set the day before.

**Live demo: [nodal-price-explorer-demo.tanglement.dev](https://nodal-price-explorer-demo.tanglement.dev)**

All market data, node names and locations are invented. Visitors share one copy.

![Price map, one node's price history and the largest price breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nodal-price-explorer/docs/main.webp)

## Try it

1. Press **Reset sample data**. The market time reads Jul 14, 17:30 and the Coast dots on the price map are red.
2. Press the **Widest gap to day-ahead** tile. The chart switches to CST_LOAD_09, and the line above it splits $191.87 into energy, congestion and loss.
3. Press **7 days**. The daily pattern repeats until the last afternoon, when real time moves far above day-ahead. The note under the chart says how many rows were read and how long the query took.
4. Press **Congestion only** above the map. The Coast zone stays red.
5. Press **Publish next interval**. A message says that 47 readings were stored and 1 rejected, and names the node and the reason. That node is marked stale under All nodes.

## What it does

| Part | What it does |
|---|---|
| Tiles | Highest price, widest gap, hub average and rejected count |
| Price map | 48 nodes coloured by price, congestion or gap to day-ahead |
| Node chart | Real-time, day-ahead and congestion for one node, with buttons for 24 hours, 3 days or 7 days |
| Price breaks | The six nodes whose real-time price moved furthest from day-ahead in 24 hours |
| All nodes | A table with search, a zone filter and sorting |
| Rejected readings | The latest readings that were not stored, with the reason |

## Why it is built this way

- **A price has to add up.** A price is rejected when it differs from energy plus congestion plus loss by about two cents or more. The same rule checks incoming readings, the latest prices and chart points. The price breaks list is not checked this way.
- **A bad reading does not leave a hole.** The node keeps its last accepted price and is marked stale. A node with no accepted reading for six hours drops out of the latest prices.
- **The database does the averaging.** Ranges longer than a day are averaged by hour in PostgreSQL, so the browser gets fewer points. The row count and query time are shown under the chart.
- **Prices load before the chart code.** The chart library is a separate file that the page fetches when it first draws the chart.

![The table of nodes and the rejected readings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nodal-price-explorer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Simulated feed] --> V[Pydantic checks]
  V -->|accepted| D[(PostgreSQL)]
  V -->|rejected, with reason| D
  D --> A[FastAPI]
  A --> B[React page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, SQLAlchemy |
| Database | PostgreSQL |
| Web | TypeScript, React 18, TanStack Query, ECharts, an SVG map, built with Vite |
| Tests | pytest against a real PostgreSQL, Vitest |

## Run it

Needs Python 3.11 or newer, Node.js 22 and a spare PostgreSQL database. The app and its tests drop and rebuild its tables.

```bash
cd projects/nodal-price-explorer
pip install -e '.[dev]'
export DATABASE_URL=postgresql://user:password@localhost:5432/nodal
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m nodal
```

Then open http://localhost:8080.

## Technical details

- **Data.** 48 nodes in four zones, with real-time prices every 15 minutes and day-ahead prices every hour. The week is generated the same way on each reset.
- **Feed.** Each publish holds one broken row: a sum that is wrong, a price out of range, or a missing number. Prices must be between -500 and 5000.
- **End of data.** After 95 publishes the app asks you to reset.
- **API.** The data routes under `/api` declare a Pydantic response model. The routes are listed at `/docs`.
- **Container.** The [Dockerfile](Dockerfile) builds one image that starts its own PostgreSQL unless `DATABASE_URL` is set.
- **Known fault.** After a reset the 7 days view fails for five of the nodes, because rounding the hourly averages breaks the price check. Which nodes fail changes as intervals are published.
- **Not included.** A live market feed, a geographic base map, sign-in, schema migrations.
