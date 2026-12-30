# Territory Week Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://smb-territory-week-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A salesperson with many small-business accounts has to choose where the week's hours go. This app
ranks accounts by expected money per hour of work, says which security product to lead with and
what to ask, and shows the quarter's forecast with and without stale deals.

**Live demo: [smb-territory-week-desk.demo.tanglement.ai](https://smb-territory-week-desk.demo.tanglement.ai)**

All companies, partners, prices and figures are invented. The scoring weights are assumptions.

## Try it

1. Set the selling hours and press **Plan my week**.
2. Press **Open** on an account.
3. Tick **Leave flagged deals out of the forecast**.
4. Under **Your own list**, load the sample and press **Rank my list**. Nothing is stored.

## Run it

```
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8061
./run.sh test
```
