# Table health monitor console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://table-health-monitor-console-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61dafb)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Someone who owns data tables needs to know when a day looks wrong, and which part of the
business moved. This console learns a normal band for each metric, marks the days outside it,
and records whether the reviewer expected them.

**Live demo: [table-health-monitor-console-demo.tanglement.ai](https://table-health-monitor-console-demo.tanglement.ai)**

All tables and numbers are invented.

![The list of monitors with their status](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/table-health-monitor-console/docs/main.webp)

## Try it

The demo keeps one shared state, so someone else's reviews may be showing. Press **Start over** at the bottom of the list first.

1. Read the list. There are four tables with eight monitors, and each row says "healthy" or how many days are to review.
2. Under orders, click the row_count metric. The chart shows a shaded normal band and a dot far below it. The panel **Why it moved** says the EU segment explains most of the drop.
3. Press **This was expected** (or **This is a real issue**), then **← All monitors**. That monitor now reads healthy.
4. Open late_rate under shipments and drag **Sensitivity** to 100%. The count of flagged days rises from 1 to 4. Press **Save sensitivity** to keep the setting.
5. Press **Components** to see the badge, sparkline, band chart and segment bars on fixed sample data.

## Screens

| Screen | What it does |
|---|---|
| Monitors | Lists each table's metrics with the last 4 weeks, the latest value and the status. Clicking a row opens the band chart, sensitivity slider and flagged days. A picked flagged day shows the segment breakdown and review buttons |
| Components | Shows the reusable chart and badge pieces |

## Why it is built this way

- **At the default sensitivity, the ordinary weekend dip in row counts is not flagged.** Each day is compared with the median of the same weekday, so a low Saturday is normal. The limit: there are only seven weeks of data, and some ordinary days in average payment amount are flagged at the default.

- **Moving the slider previews the result without saving it.** The page asks for the monitor with a trial value, and only **Save sensitivity** stores one. The limit: a saved value is shared by everyone using the demo.

- **The segment figures show where the movement was, not what caused it.** Each segment's distance from its own weekday median is divided by the total distance of the three segments. The limit: a segment moving up counts the same way as one moving down.

- **Reviews feed a suggestion, and change no setting.** When at least two alerts are marked expected, and they outnumber real issues, the list suggests lowering sensitivity. The limit: it does not say by how much.

![One monitor with its band chart and segment breakdown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/table-health-monitor-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screens] -->|JSON| A[FastAPI]
  A --> Q[(SQLite in memory)]
  A --> D[Weekday median and spread]
  A --> M[Saved sensitivity and reviews in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | React 18, TypeScript and Vite, with no chart library |
| Back end | Python, FastAPI and Pydantic |
| Data | SQLite in memory, filled from a fixed random seed |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer and Node 18 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
cd frontend && npm install && npm run build && cd ..
STATIC_DIR=frontend/dist uvicorn table_health.api:app --port 8080
```

Then open port 8080 on your own machine.

## Technical details

- **Detection:** the expected value is the weekday median. Each day's difference from it, less the typical difference, is divided by a spread taken from the median absolute deviation, or by 1% of the series median if that is larger. A day is flagged when the score passes a limit that runs from 6 (quiet) to 2 (noisy).
- **Status:** a monitor is marked for review when a flagged day in the last 10 days has no verdict. Older flagged days still show on its page.
- **State:** saved sensitivity and reviews live in the server's memory. **Start over** or a restart clears them.
- **Privacy:** there is no sign-in. A review sends your choice, with the table, metric and day it is about.
- **Data:** generated from a fixed seed, with a few planted incidents to find.
- **Tests:** they cover the planted incident, the weekend dip, the slider, a flat series, the segment shares, the review flow and bad input.
- **Not included:** connections to a real warehouse, notifications, schedules and accounts.
