# nodal-price-explorer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://nodal-price-explorer-demo.tanglement.dev

![price map, node price history and the day's largest price breaks](docs/screenshot.png)

Wholesale power has a different price at every point on the grid, and it can jump within minutes. Someone running a battery, a wind farm or a trading desk needs to see where it is expensive now, why, and how far it is from the price agreed the day before. This app shows that on a map, a chart and a table, and refuses readings that do not make sense. All market data, node names and locations are invented.

## Try it

1. Press **Reset sample data**. **Market time** reads *Jul 14, 17:30* and the Coast dots on the **Price map** are red.
2. Press the **Widest gap to day-ahead** tile. The chart switches to *CST_LOAD_09*, and the line above it splits $191.87 into energy, congestion and loss.
3. Press **7 days**. The same daily pattern repeats until the last afternoon, when real time jumps away from day-ahead. The note under the chart says how many rows were read and how long the query took.
4. Press **Congestion only** above the map. Only the Coast zone stays red.
5. Press **Publish next interval**. A message says *47 readings stored, 1 rejected* and names the node and the reason. That node is marked *stale* under **All nodes**, and the reading is listed under **Rejected readings**.

## Why it is built this way

- A price must equal energy plus congestion plus loss. One Pydantic rule checks this on incoming readings and on API responses, so a bad row becomes a visible rejection instead of a wrong chart.
- A rejected node keeps its last accepted price and says so. A gap on the map would hide the node; a guess would mislead.
- Ranges longer than a day are averaged by hour inside Postgres, so the browser never receives more points than it can draw.
- The chart library loads after the prices, so the numbers appear first on a slow phone.

## Technical details

- API: Python, FastAPI with a Pydantic response model on every data route (`/docs`), SQLAlchemy 2 over PostgreSQL 15.
- Web: TypeScript, React 18, TanStack Query, Apache ECharts, an SVG map. Built with Vite.
- Data: 48 nodes in four zones, real-time prices every 15 minutes and day-ahead prices every hour for one week, generated the same way each time.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL (snapshot, averaging, ranking, rejected readings) and Vitest (formatting, colours, filtering).
- Not included: a live market feed, a geographic base map, sign-in, schema migrations.

```sh
docker build -t nodal-price-explorer . && docker run -p 8080:8080 nodal-price-explorer
```
