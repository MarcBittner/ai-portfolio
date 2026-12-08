# forecast

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

![forecast](docs/screenshot.png)

Classic time-series forecasting and anomaly detection in pure Python: auto-selected method by backtest, a 95% band, and past-only z-score anomalies.

**Live:** https://forecast-4m5u.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and forecast the sample series.
2. Read which method the backtest selected.
3. Inspect flagged anomalies on the chart.

## Architecture

- Seven hand-rolled forecasters, no numpy and no model.
- Seasonality detection on the differenced series.
- Holdout and rolling-origin backtests.
- **Python 3.11 + FastAPI**, no-build chart UI; optional one-line summary.

## Run locally

```bash
cd projects/forecast
./run.sh setup
./run.sh demo        # offline, no keys
./run.sh serve       # http://127.0.0.1:8007
./run.sh test
```

## Tests

pytest suite in `tests/`; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
