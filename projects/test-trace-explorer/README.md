# Test trace explorer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://test-trace-explorer.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

After a hardware test, an engineer has to find where today's run parted from a good one, and show
someone else what they saw. This does that in the browser, on a phone too.

**Live demo: [test-trace-explorer.demo.tanglement.ai](https://test-trace-explorer.demo.tanglement.ai)**

All runs, channels, logs and faults are made up and generated in the browser.

![Two firings laid over each other](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-trace-explorer/docs/main.webp)

## Try it

Press **Start the tour**, or: tick **Lay over Run 14**, read **Where this run parts from the other**,
press a row to go there, then plot `p_inlet - p_chamber`. Under **Data** are a 1 ns pulse capture,
three years of stand history and 2,000 strain gauges on one plot.

## How it works

React and TypeScript (`web/src`), served as static files by a small FastAPI app.

- `signal.ts`: a min/max pyramid per channel; one exact min/max pair per pixel column, so a
  one-sample spike is never dropped. Run comparison and the odd-one-out search.
- `expr.ts`: a small parser for derived channels. Nothing typed is executed as code.
- `view.ts`: the view lives in the address; a damaged link is refused whole.
- `Plot.tsx`: canvas drawing, drag to zoom, keyboard cursor.

| Choice | Cost |
| --- | --- |
| Min/max per column, not averages | A thick noisy band hides where most samples sit |
| Canvas, not SVG | Hit testing and labels are done by hand |
| Time as seconds from recording start | Absolute timestamps would need whole nanoseconds |

## Limits

Data is generated in the browser at fixed sample rates, and analysis runs on the main thread. Real
telemetry has gaps and uneven timestamps and would be fetched in tiles from a server. No LLM is used.

## Run it

```
cd web && npm ci && npm run build && npm test && cd ..
pip install -e '.[dev]' && pytest && uvicorn traceviewer.api:app --app-dir src --port 8080
```
