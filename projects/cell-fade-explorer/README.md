# cell-fade-explorer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cell-fade-explorer-demo.tanglement.dev

![cell test table and capacity fade chart](docs/screenshot.png)

A battery engineer running cells on a test bench needs to know which ones are wearing out too fast, and why. One cycle produces tens of thousands of readings, too many to draw, and a chart that thins them carelessly can hide the one short voltage drop that matters. This demo compares eight cells, opens any cycle, and keeps that drop on screen. All cells, suppliers and readings are invented.

## Try it

The first visit after a quiet spell can take up to a minute to load.

1. In **Cells on test**, under **Voltage dropouts**, press **cycle 212** next to B-02. The line under the heading reports a sudden dip of about 400 mV, and the voltage chart shows the spike.
2. Set **Downsampling** to **Every Nth sample**. The line turns red: **This chart is hiding it**. The spike is gone from the chart, though the data still holds it.
3. Press **Zoom to the dip**. The server resends that window at full detail and the spike is back. Press **Show whole cycle**, then set **Downsampling** to **Keep peaks (min and max)**.
4. In **Capacity fade**, click any point on a line to open that cycle. Compare the two curves under **Incremental capacity**.
5. Type into **Finding for** and press **Save finding**. It appears under **Saved findings**.

## Why it is built this way

- The server thins the data, not the browser. A zoom asks for a new window, so detail grows as the window shrinks and the page never receives the whole trace.
- Each bucket keeps its lowest and highest reading. Taking every Nth reading is offered beside it so the difference can be seen, and tests hold it in place.
- A knee (the cycle where fade speeds up) comes from fitting two straight lines to the curve and accepting the second only if it is much steeper. The rule is short enough to check by hand.
- GraphQL lets the table, the fade chart and the cycle view each ask for only the fields they draw.

## Technical details

- Python 3.11, Django 5, graphene-django at `/graphql`, SQLite. NumPy for traces, downsampling, dQ/dV and the knee fit; pandas for the per-cell summary.
- React 18 and TypeScript, built with Vite. Plotly.js (basic bundle).
- Cycle summaries are stored in SQL. Raw traces are generated on request from a fixed seed and stand in for a cycler data store.
- One Docker image, served by gunicorn with WhiteNoise. Data resets on restart, and visitors share the findings list, which keeps the newest 40.
- Tests: pytest covers the downsampling, the dip measure, the knee fit and the GraphQL API; Jest covers the chart zoom handling and API errors. Both run in CI.
- Not included: sign-in, file import from real cyclers, React Relay, query cost limits.

```sh
docker build -t cell-fade-explorer . && docker run -p 8080:8080 cell-fade-explorer
```
