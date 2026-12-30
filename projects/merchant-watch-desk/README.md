# Merchant Watch Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://merchant-watch-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00)](https://www.sqlalchemy.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A team that watches merchants selling on instalments has to know which alerts are right, which are
noise, and what a new limit would change before it goes live. This desk does those three things.

**Live demo: [merchant-watch-desk-demo.tanglement.dev](https://merchant-watch-desk-demo.tanglement.dev)**

All merchants and figures are invented.

## Try it

A tour on the page leads through these steps.

1. Open an alert in **Queue**. The chart shows the figure day by day against its limit. Mark it **Real problem** or **False alarm**.
2. Open Glowhaus Beauty. Its orders jumped because of a sale, so **False alarm** is the right answer.
3. Under **Monitors**, set **Missed first instalments** to 9 and press **Replay**, then try 8. At 8 the problems are found sooner and there are more false alarms.
4. Press **Publish**. The queue is rebuilt from your rule.
5. Under **Your data**, paste your own daily figures as CSV and the same monitors run on them.

## How it works

- **Four monitors:** missed first instalments, refunds, disputes and a jump in order volume, each over a window of days.
- **One alert per problem:** an alert stays the same one until its monitor has been quiet for seven days.
- **Decisions survive a new limit:** a decision stays with the alert when it now fires up to three weeks earlier or later.
- **Replay:** the draft rule and the published rule run over the same figures, side by side.
- **State:** each browser has its own rules, decisions and pasted figures, kept in SQLite through SQLAlchemy.
- **Limits:** no sign-in, no live data feed and no notifications. Scores on planted problems say little about real merchants.

## Run it

Needs Python 3.11 or newer, and Node 22 for the page.

```bash
cd projects/merchant-watch-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm test && npm run build && cd ..
pytest
WEB_DIST=web/dist uvicorn merchantwatch.api:app --port 8080
```
