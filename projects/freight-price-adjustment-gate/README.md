# freight-price-adjustment-gate

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A freight pricing service where no price adjustment, whether an AI proposed it or a person did, reaches traffic until it passes verification guardrails, and none is kept until a live experiment shows it earned more. Quote events flow through a pipeline (ingest, price with a fitted cost model, adjust, margin floor, book). Half of the quotes an adjustment touches stay on the model price as a holdback, and the page measures win rate and profit per quote on both arms as events arrive.

**Live:** https://freight-price-adjustment-gate-demo.tanglement.ai · all lanes, quotes and rates are synthetic, and approving simulates the change.

## Try this (about three minutes)

1. Read the guardrail table on **Raise every lane by 15%** (AI) and **Cut every lane by 10%** (human). Both are blocked and their buttons are disabled: one exceeds the 12% move limit, the other drives margin under the 5% floor.
2. Press **Run 600 events** on **Raise Chicago to Dallas by 5%** (AI). The experiment table shows control against treatment. Press it twice more: once 60+ quotes sit in each arm and z passes 1.64, the verdict turns to **keep** and **Approve** works.
3. Run **Raise Los Angeles to Phoenix by 6%** (human proposal). It is measured by the same rules as the AI one.
4. Run **Raise Minneapolis to Kansas City by 9%** (AI). It passes every guardrail, but the measured result is not a keep: press **Approve** and it is refused, with the reason shown.
5. Open **Pipeline observability** for per-stage p95 latency, counters and the last events, or `/metrics` for the Prometheus text.

## Technical details

- Python 3.11, FastAPI, pure-Python cost model (ordinary least squares on 600 synthetic historical lanes; features: miles, weight, fuel index, peak season).
- Pipeline: a micro-batched in-process queue; each event is timed per stage and fed into Prometheus-style histograms, counters and a queue-depth gauge at `/metrics`. Throughput is printed per run.
- Guardrails (`guardrails.py`): bounded move, mean margin floor, peak-season cut cap, minimum evidence. A runtime floor also clamps every quote so a bad adjustment cannot book below the margin floor.
- Experiment (`experiment.py`): deterministic hash assignment, two-arm profit per quote, Welch-style z; keep needs z >= 1.64 and 60+ quotes per arm. `/api/decide` refuses an approval the measurement does not support.
- Win probability is a logistic in price over a per-lane market rate; this is a simulation, not market data.
- Tests: `./run.sh test` (guardrails, assignment balance, model fit, API paths, metrics). In-memory state, rebuilt on start. Container contract: `GET /health`, `$PORT`, non-root.
